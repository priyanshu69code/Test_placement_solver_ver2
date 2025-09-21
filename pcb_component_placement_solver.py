"""
PCB Component Placement Solver

This module implements an algorithmic solution to place 5 components on a PCB board
while satisfying all hard constraints specified in the assignment.

Algorithm approach:
1. First place the edge-constrained components (USB, MikroBus connectors)
2. Then place the microcontroller near the center to satisfy the center of mass constraint
3. Finally place the crystal to satisfy the proximity constraint while avoiding the keep-out zone

The algorithm uses constraint-based optimization with a mix of systematic placement
and local adjustments to find valid configurations.
"""

import random
import math
import numpy as np
from Test_placement_solver_ver2 import validate_placement, score_placement, plot_placement

# Constants from the assignment
BOARD_DIMS = (50, 50)
PROXIMITY_RADIUS = 10.0
CENTER_OF_MASS_RADIUS = 2.0
KEEPOUT_ZONE_DIMS = (10, 20)

# Component dimensions (width, height)
COMPONENT_DIMS = {
    'USB_CONNECTOR': (5, 5),
    'MICROCONTROLLER': (5, 5),
    'CRYSTAL': (5, 5),
    'MIKROBUS_CONNECTOR_1': (5, 15),
    'MIKROBUS_CONNECTOR_2': (5, 15),
}

def get_center(comp):
    """Calculate the center coordinates of a component."""
    return (comp['x'] + comp['w'] / 2, comp['y'] + comp['h'] / 2)

def distance(p1, p2):
    """Calculate the Euclidean distance between two points."""
    return math.sqrt((p2[0] - p1[0])**2 + (p2[1] - p1[1])**2)

def calculate_center_of_mass(placement):
    """Calculate the center of mass of all components."""
    centers = [get_center(comp) for comp in placement.values()]
    com_x = sum(c[0] for c in centers) / len(centers)
    com_y = sum(c[1] for c in centers) / len(centers)
    return (com_x, com_y)

def check_overlap(comp1, comp2):
    """Check if two components overlap."""
    return not (comp1['x'] + comp1['w'] <= comp2['x'] or comp1['x'] >= comp2['x'] + comp2['w'] or
                comp1['y'] + comp1['h'] <= comp2['y'] or comp1['y'] >= comp2['y'] + comp2['h'])

def is_on_edge(comp):
    """Check if a component is on the edge of the board."""
    return (comp['x'] == 0 or comp['y'] == 0 or
            comp['x'] + comp['w'] == BOARD_DIMS[0] or comp['y'] + comp['h'] == BOARD_DIMS[1])

def get_keepout_zone(usb_comp):
    """Get the keepout zone based on USB connector placement."""
    usb_cx, usb_cy = get_center(usb_comp)
    zone_w, zone_h_inward = KEEPOUT_ZONE_DIMS

    if usb_comp['y'] == 0:  # USB at top edge
        return {'x': usb_cx - zone_w / 2, 'y': 0, 'w': zone_w, 'h': zone_h_inward}
    elif usb_comp['y'] + usb_comp['h'] == BOARD_DIMS[1]:  # USB at bottom edge
        return {'x': usb_cx - zone_w / 2, 'y': BOARD_DIMS[1] - zone_h_inward, 'w': zone_w, 'h': zone_h_inward}
    elif usb_comp['x'] == 0:  # USB at left edge
        return {'x': 0, 'y': usb_cy - zone_w / 2, 'w': zone_h_inward, 'h': zone_w}
    else:  # USB at right edge
        return {'x': BOARD_DIMS[0] - zone_h_inward, 'y': usb_cy - zone_w / 2, 'w': zone_h_inward, 'h': zone_w}

def line_intersects_rectangle(p1, p2, rect):
    """Check if line segment from p1 to p2 intersects with rectangle rect."""
    def ccw(A, B, C):
        return (C[1] - A[1]) * (B[0] - A[0]) > (B[1] - A[1]) * (C[0] - A[0])

    def intersect(A, B, C, D):
        return ccw(A, C, D) != ccw(B, C, D) and ccw(A, B, C) != ccw(A, B, D)

    # Rectangle corners
    tl = (rect['x'], rect['y'])
    tr = (rect['x'] + rect['w'], rect['y'])
    bl = (rect['x'], rect['y'] + rect['h'])
    br = (rect['x'] + rect['w'], rect['y'] + rect['h'])

    # Check if line intersects any edge of the rectangle
    return (intersect(p1, p2, tl, tr) or
            intersect(p1, p2, tr, br) or
            intersect(p1, p2, br, bl) or
            intersect(p1, p2, bl, tl))

def point_in_rectangle(p, rect):
    """Check if point p is inside rectangle rect."""
    return (rect['x'] <= p[0] <= rect['x'] + rect['w'] and
            rect['y'] <= p[1] <= rect['y'] + rect['h'])

def place_edge_component(component_name, w, h, placement, edge=None):
    """Place a component on the specified edge or any edge if not specified."""
    edges = ['top', 'bottom', 'left', 'right'] if edge is None else [edge]
    random.shuffle(edges)

    for edge in edges:
        positions = []

        if edge == 'top':
            for x in range(0, BOARD_DIMS[0] - w + 1):
                positions.append({'x': x, 'y': 0, 'w': w, 'h': h})
        elif edge == 'bottom':
            for x in range(0, BOARD_DIMS[0] - w + 1):
                positions.append({'x': x, 'y': BOARD_DIMS[1] - h, 'w': w, 'h': h})
        elif edge == 'left':
            for y in range(0, BOARD_DIMS[1] - h + 1):
                positions.append({'x': 0, 'y': y, 'w': w, 'h': h})
        elif edge == 'right':
            for y in range(0, BOARD_DIMS[1] - h + 1):
                positions.append({'x': BOARD_DIMS[0] - w, 'y': y, 'w': w, 'h': h})

        # Shuffle positions for randomness
        random.shuffle(positions)

        for pos in positions:
            # Check if this position overlaps with any existing component
            overlap = False
            for name, comp in placement.items():
                if check_overlap(pos, comp):
                    overlap = True
                    break

            if not overlap:
                placement[component_name] = pos
                return True

    return False

def place_usb_connector(placement):
    """Place the USB connector on any edge."""
    w, h = COMPONENT_DIMS['USB_CONNECTOR']
    return place_edge_component('USB_CONNECTOR', w, h, placement)

def place_mikrobus_connectors(placement):
    """Place the MikroBus connectors on opposite edges."""
    # We'll try all possible opposite edge configurations
    edge_pairs = [
        ('top', 'bottom'),
        ('left', 'right')
    ]
    random.shuffle(edge_pairs)

    for edge1, edge2 in edge_pairs:
        # Try both orientations of the MikroBus connectors
        orientations = [
            COMPONENT_DIMS['MIKROBUS_CONNECTOR_1'],  # Original orientation
            (COMPONENT_DIMS['MIKROBUS_CONNECTOR_1'][1], COMPONENT_DIMS['MIKROBUS_CONNECTOR_1'][0])  # 90° rotated
        ]

        for w, h in orientations:
            # Create a temporary copy of the placement
            temp_placement = placement.copy()

            if place_edge_component('MIKROBUS_CONNECTOR_1', w, h, temp_placement, edge1):
                if place_edge_component('MIKROBUS_CONNECTOR_2', w, h, temp_placement, edge2):
                    # Both connectors placed successfully
                    placement.update(temp_placement)
                    return True

    return False

def place_microcontroller(placement):
    """Place the microcontroller to help satisfy the center of mass constraint."""
    w, h = COMPONENT_DIMS['MICROCONTROLLER']

    # Start near the center of the board to help with center of mass constraint
    center_x = BOARD_DIMS[0] // 2 - w // 2
    center_y = BOARD_DIMS[1] // 2 - h // 2

    # Create a grid of candidate positions, starting from the center
    candidates = []
    for dx in range(-15, 16, 1):
        for dy in range(-15, 16, 1):
            x = center_x + dx
            y = center_y + dy
            if 0 <= x <= BOARD_DIMS[0] - w and 0 <= y <= BOARD_DIMS[1] - h:
                candidates.append((x, y))

    # Sort by distance from center to try closest positions first
    candidates.sort(key=lambda pos: distance(pos, (center_x, center_y)))

    # Try each candidate position
    for x, y in candidates:
        comp = {'x': x, 'y': y, 'w': w, 'h': h}

        # Check for overlaps
        overlap = False
        for name, existing_comp in placement.items():
            if check_overlap(comp, existing_comp):
                overlap = True
                break

        if not overlap:
            placement['MICROCONTROLLER'] = comp

            # Calculate center of mass with the current components
            # We'll add a placeholder for the crystal to estimate
            crystal_w, crystal_h = COMPONENT_DIMS['CRYSTAL']
            temp_placement = placement.copy()
            temp_placement['CRYSTAL'] = {'x': x + w, 'y': y, 'w': crystal_w, 'h': crystal_h}

            com = calculate_center_of_mass(temp_placement)
            board_center = (BOARD_DIMS[0] / 2, BOARD_DIMS[1] / 2)

            if distance(com, board_center) <= CENTER_OF_MASS_RADIUS + 1:  # +1 to give some margin
                return True

            # If center of mass is too far, try another position
            del placement['MICROCONTROLLER']

    return False

def place_crystal(placement):
    """Place the crystal within PROXIMITY_RADIUS of microcontroller and avoiding keepout zone."""
    micro = placement['MICROCONTROLLER']
    micro_center = get_center(micro)
    w, h = COMPONENT_DIMS['CRYSTAL']
    keepout = get_keepout_zone(placement['USB_CONNECTOR'])

    # Create candidate positions in a circle around the microcontroller
    candidates = []
    for angle in range(0, 360, 5):  # 5-degree increments
        for r in range(1, int(PROXIMITY_RADIUS) + 1):
            rad = math.radians(angle)
            dx = r * math.cos(rad)
            dy = r * math.sin(rad)

            x = int(micro_center[0] - w/2 + dx)
            y = int(micro_center[1] - h/2 + dy)

            if 0 <= x <= BOARD_DIMS[0] - w and 0 <= y <= BOARD_DIMS[1] - h:
                candidates.append((x, y))

    # Shuffle candidates for randomness
    random.shuffle(candidates)

    # Try each candidate position
    for x, y in candidates:
        comp = {'x': x, 'y': y, 'w': w, 'h': h}
        crystal_center = get_center(comp)

        # Check if within proximity radius
        if distance(crystal_center, micro_center) > PROXIMITY_RADIUS:
            continue

        # Check for overlaps
        overlap = False
        for name, existing_comp in placement.items():
            if check_overlap(comp, existing_comp):
                overlap = True
                break

        if overlap:
            continue

        # Check if connection line intersects keepout zone
        if line_intersects_rectangle(crystal_center, micro_center, keepout):
            continue

        # Check if the crystal itself overlaps with keepout zone
        crystal_corners = [
            (comp['x'], comp['y']),
            (comp['x'] + w, comp['y']),
            (comp['x'], comp['y'] + h),
            (comp['x'] + w, comp['y'] + h)
        ]

        crystal_in_keepout = any(point_in_rectangle(p, keepout) for p in crystal_corners)
        if crystal_in_keepout:
            continue

        # Check center of mass constraint
        test_placement = placement.copy()
        test_placement['CRYSTAL'] = comp
        com = calculate_center_of_mass(test_placement)
        board_center = (BOARD_DIMS[0] / 2, BOARD_DIMS[1] / 2)

        if distance(com, board_center) <= CENTER_OF_MASS_RADIUS:
            placement['CRYSTAL'] = comp
            return True

    return False

def solve_placement(max_attempts=1000):
    """
    Main algorithm to solve the component placement problem.

    Attempts to place all 5 components in a way that satisfies all constraints.
    Returns a valid placement dictionary or None if failed after max attempts.
    """
    for attempt in range(max_attempts):
        placement = {}

        # Step 1: Place the USB connector
        if not place_usb_connector(placement):
            continue

        # Step 2: Place the MikroBus connectors
        if not place_mikrobus_connectors(placement):
            continue

        # Step 3: Place the microcontroller
        if not place_microcontroller(placement):
            continue

        # Step 4: Place the crystal
        if not place_crystal(placement):
            continue

        # Validate the placement to make sure all constraints are met
        if validate_placement(placement):
            return placement

    return None

if __name__ == "__main__":
    # Set random seed for reproducibility
    random.seed(42)

    print("Starting PCB component placement algorithm...")
    placement = solve_placement()

    if placement:
        print("\n✅ A valid solution has been found!")

        # Calculate and display the score
        score_placement(placement)

        # Visualize the placement
        plot_placement(placement)
    else:
        print("\n❌ Failed to find a valid placement after maximum attempts.")
