import heapq

def manhattan_distance(node, goal):
    """Heuristic function h(n): Manhattan distance on a grid."""
    return abs(node[0] - goal[0]) + abs(node[1] - goal[1])

def a_star_search(grid, start, goal):
    rows, cols = len(grid), len(grid[0])
    
    # Priority Queue stores tuples of: (f_score, current_node)
    open_set = []
    heapq.heappush(open_set, (manhattan_distance(start, goal), start))
    
    # Tracking exact cost from start to node g(n)
    g_score = {start: 0}
    
    # Path reconstruction map: node -> parent node
    came_from = {}
    
    # Valid movement vectors: Up, Down, Left, Right
    neighbors = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    
    while open_set:
        _, current = heapq.heappop(open_set)
        
        # Target reached -> Reconstruct path
        if current == goal:
            path = []
            while current in came_from:
                path.append(current)
                current = came_from[current]
            path.append(start)
            return path[::-1]  # Return path from start to goal
        
        for dx, dy in neighbors:
            neighbor = (current[0] + dx, current[1] + dy)
            nx, ny = neighbor
            
            # Check grid bounds and obstacle collisions
            if 0 <= nx < rows and 0 <= ny < cols and grid[nx][ny] == 0:
                tentative_g = g_score[current] + 1  # Step cost is 1
                
                # If path to neighbor is better than any previous path
                if neighbor not in g_score or tentative_g < g_score[neighbor]:
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    f_score = tentative_g + manhattan_distance(neighbor, goal)
                    heapq.heappush(open_set, (f_score, neighbor))
                    
    return None  # No path found

# Define grid: 0 = Walkable, 1 = Obstacle
grid = [
    [0, 0, 0, 0, 0],
    [0, 1, 1, 1, 0],
    [0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0]
]

start_pos = (0, 0)
goal_pos = (4, 4)

path = a_star_search(grid, start_pos, goal_pos)
print("Optimal Path:", path)
