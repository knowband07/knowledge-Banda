import sys

from crossword import *


class CrosswordCreator():

    def __init__(self, crossword):
        """
        Create new CSP crossword generate.
        """
        self.crossword = crossword
        self.domains = {
            var: self.crossword.words.copy()
            for var in self.crossword.variables
        }

    def letter_grid(self, assignment):
        """
        Return 2D array representing a given assignment.
        """
        letters = [
            [None for _ in range(self.crossword.width)]
            for _ in range(self.crossword.height)
        ]
        for variable, word in assignment.items():
            direction = variable.direction
            for k in range(len(word)):
                i = variable.i + (k if direction == Variable.DOWN else 0)
                j = variable.j + (k if direction == Variable.ACROSS else 0)
                letters[i][j] = word[k]
        return letters

    def print(self, assignment):
        """
        Print crossword assignment to the terminal.
        """
        letters = self.letter_grid(assignment)
        for i in range(self.crossword.height):
            for j in range(self.crossword.width):
                if self.crossword.structure[i][j]:
                    print(letters[i][j] or " ", end="")
                else:
                    # Use # for Windows compatibility instead of Unicode block
                    try:
                        print("█", end="")
                    except UnicodeEncodeError:
                        print("#", end="")
            print()

    def save(self, assignment, filename):
        """
        Save crossword assignment to an image file.
        """
        from PIL import Image, ImageDraw, ImageFont
        cell_size = 100
        cell_border = 2
        interior_size = cell_size - 2 * cell_border
        letters = self.letter_grid(assignment)

        # Create a blank canvas
        img = Image.new(
            "RGBA",
            (self.crossword.width * cell_size,
             self.crossword.height * cell_size),
            "black"
        )
        font = ImageFont.truetype("assets/fonts/OpenSans-Regular.ttf", 80)
        draw = ImageDraw.Draw(img)

        for i in range(self.crossword.height):
            for j in range(self.crossword.width):

                rect = [
                    (j * cell_size + cell_border,
                     i * cell_size + cell_border),
                    ((j + 1) * cell_size - cell_border,
                     (i + 1) * cell_size - cell_border)
                ]
                if self.crossword.structure[i][j]:
                    draw.rectangle(rect, fill="white")
                    if letters[i][j]:
                        _, _, w, h = draw.textbbox((0, 0), letters[i][j], font=font)
                        draw.text(
                            (rect[0][0] + ((interior_size - w) / 2),
                             rect[0][1] + ((interior_size - h) / 2) - 10),
                            letters[i][j], fill="black", font=font
                        )

        img.save(filename)

    def solve(self):
        """
        Enforce node and arc consistency, and then solve the CSP.
        """
        self.enforce_node_consistency()
        self.ac3()
        return self.backtrack(dict())

    def enforce_node_consistency(self):
        """
        Update `self.domains` such that each variable is node-consistent.
        (Remove any values that are inconsistent with a variable's unary
         constraints; in this case, the length of the word.)
        """
        for variable in self.domains:
            # Remove words that don't match the variable's length
            words_to_remove = set()
            for word in self.domains[variable]:
                if len(word) != variable.length:
                    words_to_remove.add(word)
            self.domains[variable] -= words_to_remove

    def revise(self, x, y):
        """
        Make variable `x` arc consistent with variable `y`.
        To do so, remove values from `self.domains[x]` for which there is no
        possible corresponding value for `y` in `self.domains[y]`.

        Return True if a revision was made to the domain of `x`; return
        False if no revision was made.
        """
        revised = False
        overlap = self.crossword.overlaps[x, y]
        
        # If there's no overlap, x is already arc consistent with y
        if overlap is None:
            return False
        
        i, j = overlap  # i is index in x, j is index in y
        
        # Check each value in x's domain
        words_to_remove = set()
        for word_x in self.domains[x]:
            # Check if there's any word in y's domain that matches at the overlap
            has_match = False
            for word_y in self.domains[y]:
                if word_x[i] == word_y[j]:
                    has_match = True
                    break
            
            # If no match found, remove this word from x's domain
            if not has_match:
                words_to_remove.add(word_x)
                revised = True
        
        self.domains[x] -= words_to_remove
        return revised

    def ac3(self, arcs=None):
        """
        Update `self.domains` such that each variable is arc consistent.
        If `arcs` is None, begin with initial list of all arcs in the problem.
        Otherwise, use `arcs` as the initial list of arcs to make consistent.

        Return True if arc consistency is enforced and no domains are empty;
        return False if one or more domains end up empty.
        """
        # Initialize queue with all arcs if arcs is None
        if arcs is None:
            queue = []
            for x in self.crossword.variables:
                for y in self.crossword.variables:
                    if x != y and self.crossword.overlaps[x, y] is not None:
                        queue.append((x, y))
        else:
            queue = list(arcs)
        
        # Process arcs until queue is empty
        while queue:
            x, y = queue.pop(0)
            
            # Revise x with respect to y
            if self.revise(x, y):
                # If domain becomes empty, return False
                if len(self.domains[x]) == 0:
                    return False
                
                # Add arcs from neighbors of x (except y) back to queue
                for z in self.crossword.neighbors(x):
                    if z != y:
                        queue.append((z, x))
        
        return True

    def assignment_complete(self, assignment):
        """
        Return True if `assignment` is complete (i.e., assigns a value to each
        crossword variable); return False otherwise.
        """
        return len(assignment) == len(self.crossword.variables)

    def consistent(self, assignment):
        """
        Return True if `assignment` is consistent (i.e., words fit in crossword
        puzzle without conflicting characters); return False otherwise.
        """
        # Check that all values are distinct
        values = list(assignment.values())
        if len(values) != len(set(values)):
            return False
        
        # Check that each value has the correct length
        for variable, word in assignment.items():
            if len(word) != variable.length:
                return False
        
        # Check for conflicts between neighboring variables
        for variable, word in assignment.items():
            neighbors = self.crossword.neighbors(variable)
            for neighbor in neighbors:
                if neighbor in assignment:
                    overlap = self.crossword.overlaps[variable, neighbor]
                    if overlap is not None:
                        i, j = overlap
                        if word[i] != assignment[neighbor][j]:
                            return False
        
        return True

    def order_domain_values(self, var, assignment):
        """
        Return a list of values in the domain of `var`, in order by
        the number of values they rule out for neighboring variables.
        The first value in the list, for example, should be the one
        that rules out the fewest values among the neighbors of `var`.
        """
        def count_eliminated(value):
            """Count how many values are eliminated for neighboring unassigned variables."""
            count = 0
            for neighbor in self.crossword.neighbors(var):
                # Skip neighbors that are already assigned
                if neighbor in assignment:
                    continue
                
                overlap = self.crossword.overlaps[var, neighbor]
                if overlap is not None:
                    i, j = overlap
                    # Count how many values in neighbor's domain would be eliminated
                    for neighbor_value in self.domains[neighbor]:
                        if value[i] != neighbor_value[j]:
                            count += 1
            return count
        
        # Get all values in var's domain and sort by eliminated count
        values = list(self.domains[var])
        values.sort(key=count_eliminated)
        return values

    def select_unassigned_variable(self, assignment):
        """
        Return an unassigned variable not already part of `assignment`.
        Choose the variable with the minimum number of remaining values
        in its domain. If there is a tie, choose the variable with the highest
        degree. If there is a tie, any of the tied variables are acceptable
        return values.
        """
        unassigned = [var for var in self.crossword.variables if var not in assignment]
        
        if not unassigned:
            return None
        
        # Sort by MRV (minimum remaining values), then by degree (highest first)
        unassigned.sort(key=lambda var: (
            len(self.domains[var]),  # MRV: fewer remaining values first
            -len(self.crossword.neighbors(var))  # Degree: more neighbors first (negative for descending)
        ))
        
        return unassigned[0]

    def backtrack(self, assignment):
        """
        Using Backtracking Search, take as input a partial assignment for the
        crossword and return a complete assignment if possible to do so.

        `assignment` is a mapping from variables (keys) to words (values).

        If no assignment is possible, return None.
        """
        # If assignment is complete, return it
        if self.assignment_complete(assignment):
            return assignment
        
        # Select an unassigned variable
        var = self.select_unassigned_variable(assignment)
        if var is None:
            return None
        
        # Try each value in the variable's domain, ordered by least-constraining values
        for value in self.order_domain_values(var, assignment):
            # Create a new assignment with this value
            new_assignment = assignment.copy()
            new_assignment[var] = value
            
            # Check if this assignment is consistent
            if self.consistent(new_assignment):
                # Maintain arc consistency (optional optimization)
                # Save current domains
                old_domains = {v: self.domains[v].copy() for v in self.domains}
                
                # Update domains to reflect the new assignment
                # Remove the assigned value from other variables' domains
                for other_var in self.crossword.variables:
                    if other_var != var and value in self.domains[other_var]:
                        self.domains[other_var].remove(value)
                
                # Enforce arc consistency with arcs involving the newly assigned variable
                arcs_to_check = []
                for neighbor in self.crossword.neighbors(var):
                    if neighbor not in new_assignment:
                        arcs_to_check.append((neighbor, var))
                
                # Run AC3 on the relevant arcs
                if arcs_to_check:
                    ac3_result = self.ac3(arcs_to_check)
                    if not ac3_result:
                        # AC3 failed, restore domains and try next value
                        for v in self.domains:
                            self.domains[v] = old_domains[v].copy()
                        continue
                
                # Recursively try to complete the assignment
                result = self.backtrack(new_assignment)
                if result is not None:
                    return result
                
                # Restore domains if backtracking failed
                for v in self.domains:
                    self.domains[v] = old_domains[v].copy()
        
        # No value worked, return None
        return None


def main():

    # Check usage
    if len(sys.argv) not in [3, 4]:
        sys.exit("Usage: python generate.py structure words [output]")

    # Parse command-line arguments
    structure = sys.argv[1]
    words = sys.argv[2]
    output = sys.argv[3] if len(sys.argv) == 4 else None

    # Generate crossword
    crossword = Crossword(structure, words)
    creator = CrosswordCreator(crossword)
    assignment = creator.solve()

    # Print result
    if assignment is None:
        print("No solution.")
    else:
        creator.print(assignment)
        if output:
            creator.save(assignment, output)


if __name__ == "__main__":
    main()
