import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Marca from './Marca.jsx'

const EMPRESA = { nombre: 'Empresa Demo S.A.S.', tiene_logo: true, logo: 'abc123', version: 4 }

describe('Marca', () => {
  it('muestra el logo con la huella de su contenido', () => {
    render(<Marca empresa={EMPRESA} />)
    expect(screen.getByRole('img', { name: EMPRESA.nombre })).toHaveAttribute(
      'src',
      '/api/configuracion/logo/?v=abc123',
    )
  })

  it('si la imagen falla, muestra el nombre y no una imagen rota (AUD-86)', () => {
    render(<Marca empresa={EMPRESA} />)
    fireEvent.error(screen.getByRole('img'))
    expect(screen.queryByRole('img')).toBeNull()
    expect(screen.getByText(EMPRESA.nombre)).toBeInTheDocument()
  })

  it('vuelve a intentar si cambia el logo y al volver la señal', () => {
    const { rerender } = render(<Marca empresa={EMPRESA} />)
    fireEvent.error(screen.getByRole('img'))
    rerender(<Marca empresa={{ ...EMPRESA, logo: 'otro' }} />)
    fireEvent.error(screen.getByRole('img'))
    expect(screen.queryByRole('img')).toBeNull()
    fireEvent(window, new Event('online'))
    expect(screen.getByRole('img')).toHaveAttribute('src', '/api/configuracion/logo/?v=otro')
  })

  it('sin logo muestra el nombre, y sin empresa, SCM', () => {
    const { rerender } = render(<Marca empresa={{ nombre: 'Sin logo', tiene_logo: false }} />)
    expect(screen.getByText('Sin logo')).toBeInTheDocument()
    rerender(<Marca empresa={null} />)
    expect(screen.getByText('SCM')).toBeInTheDocument()
  })
})
