export type Product = {
  id: string
  name: string
  sku: string
  category: string
  quantity: number
  shelf: string
  x: number
  z: number
  lowStock?: boolean
}

// All values below are intentionally illustrative and isolated from SQLite.
export const demoProducts: Product[] = [
  { id: 'p1', name: 'Wireless Scanner', sku: 'DEMO-EQ-014', category: 'Equipment', quantity: 28, shelf: 'A-03', x: -5.5, z: -2.9 },
  { id: 'p2', name: 'Transit Tote', sku: 'DEMO-PK-008', category: 'Packaging', quantity: 12, shelf: 'A-04', x: -4.6, z: -2.9 },
  { id: 'p3', name: 'Safety Gloves', sku: 'DEMO-SF-021', category: 'Safety', quantity: 6, shelf: 'B-02', x: -1.8, z: -2.9, lowStock: true },
  { id: 'p4', name: 'Thermal Label Roll', sku: 'DEMO-PK-032', category: 'Packaging', quantity: 42, shelf: 'B-05', x: 0.4, z: -2.9 },
  { id: 'p5', name: 'Handheld Terminal', sku: 'DEMO-EQ-005', category: 'Equipment', quantity: 9, shelf: 'C-01', x: 3.3, z: -2.9 },
  { id: 'p6', name: 'Return Carton', sku: 'DEMO-PK-011', category: 'Packaging', quantity: 3, shelf: 'C-03', x: 5.2, z: -2.9, lowStock: true },
  { id: 'p7', name: 'Protective Wrap', sku: 'DEMO-PK-018', category: 'Packaging', quantity: 25, shelf: 'D-04', x: -5.5, z: 2.3 },
  { id: 'p8', name: 'Dock Beacon', sku: 'DEMO-EQ-029', category: 'Equipment', quantity: 14, shelf: 'D-06', x: -1.8, z: 2.3 },
  { id: 'p9', name: 'Spare Wheel Kit', sku: 'DEMO-MR-007', category: 'Robot parts', quantity: 5, shelf: 'E-02', x: 1.0, z: 2.3, lowStock: true },
  { id: 'p10', name: 'Battery Module', sku: 'DEMO-MR-013', category: 'Robot parts', quantity: 17, shelf: 'E-04', x: 4.2, z: 2.3 },
]

export type Robot = { id: string; state: 'Moving' | 'Picking' | 'Charging'; battery: number; path: [number, number][] }

export const demoRobots: Robot[] = [
  { id: 'DEMO-01', state: 'Moving', battery: 82, path: [[-7, 4.4], [-5.5, -2.9], [-1.8, -2.9], [4.5, 4.7]] },
  { id: 'DEMO-02', state: 'Picking', battery: 64, path: [[7, 4.4], [5.2, -2.9], [0.4, -2.9], [-4.5, 4.7]] },
  { id: 'DEMO-03', state: 'Charging', battery: 31, path: [[-7, 4.4], [-5.5, 2.3], [0, 4.7], [0, 4.7]] },
]

export const demoOrders = [
  { day: '08:00', orders: 18 }, { day: '10:00', orders: 25 }, { day: '12:00', orders: 31 },
  { day: '14:00', orders: 29 }, { day: '16:00', orders: 38 }, { day: '18:00', orders: 34 },
]

export const existingScreens = [
  'Warehouse Overview', 'AI Product Detection', 'Inventory Management', 'Customer Orders',
  'Robot Simulation', 'Route Optimisation', 'Performance Analytics', 'About the Project',
]
