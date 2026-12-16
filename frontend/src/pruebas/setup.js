import 'fake-indexeddb/auto'
// Se carga antes de cada archivo de pruebas (#24)
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(() => cleanup())
