import random


def random_chromosome(size: int) -> list[int]:
    """Generates a random chromosome allowing row duplicates (1-indexed)."""
    return [random.randint(1, size) for _ in range(size)]


def calculate_fitness(chromosome: list[int], max_fitness: int) -> int:
    """Calculates non-attacking queen pairs."""
    n = len(chromosome)
    collisions = 0

    for i in range(n):
        for j in range(i + 1, n):
            # Same row or same diagonal collision
            same_row = chromosome[i] == chromosome[j]
            same_diagonal = abs(chromosome[i] - chromosome[j]) == abs(i - j)

            if same_row or same_diagonal:
                collisions += 1

    return max_fitness - collisions


def reproduce(parent1: list[int], parent2: list[int]) -> list[int]:
    """Performs single-point crossover between two parent chromosomes."""
    n = len(parent1)
    crossover_point = random.randint(1, n - 1)
    return parent1[:crossover_point] + parent2[crossover_point:]


def mutate(chromosome: list[int]) -> list[int]:
    """Randomly mutates one gene in the chromosome."""
    n = len(chromosome)
    gene_idx = random.randrange(n)
    new_value = random.randint(1, n)
    chromosome[gene_idx] = new_value
    return chromosome


def generate_next_population(
    population: list[list[int]],
    fitnesses: list[int],
    max_fitness: int,
    mutation_rate: float = 0.03,
) -> list[list[int]]:
    """Breeds a new generation using fitness-proportional selection."""
    pop_size = len(population)
    new_population = []

    for _ in range(pop_size):
        # Select two parents based on fitness probability
        parent1, parent2 = random.choices(population, weights=fitnesses, k=2)

        child = reproduce(parent1, parent2)

        if random.random() < mutation_rate:
            child = mutate(child)

        new_population.append(child)

    return new_population


def print_board(chromosome: list[int]) -> None:
    """Prints an N x N chessboard representation of the chromosome."""
    n = len(chromosome)
    for row in range(n, 0, -1):
        line = ["Q" if chromosome[col] == row else "." for col in range(n)]
        print(" ".join(line))


def solve_n_queens(n: int, population_size: int = 100) -> None:
    max_fitness = (n * (n - 1)) // 2
    population = [random_chromosome(n) for _ in range(population_size)]
    generation = 1

    print(f"Target Max Fitness: {max_fitness}\n")

    while True:
        # Evaluate fitness for the current population once per generation
        fitnesses = [calculate_fitness(chrom, max_fitness) for chrom in population]
        best_fitness = max(fitnesses)

        print(
            f"=== Generation {generation} === | Best Fitness: {best_fitness}/{max_fitness}"
        )

        # Check if any candidate reached target fitness
        if max_fitness in fitnesses:
            solution_idx = fitnesses.index(max_fitness)
            solution = population[solution_idx]

            print(f"\nSolved in Generation {generation}!")
            print(f"Chromosome: {solution} | Fitness: {max_fitness}\n")
            print("Board Visual:")
            print_board(solution)
            break

        # Generate next generation
        population = generate_next_population(population, fitnesses, max_fitness)
        generation += 1


if __name__ == "__main__":
    num_queens = int(input("Enter Number of Queens (e.g., 8): "))
    solve_n_queens(num_queens)
