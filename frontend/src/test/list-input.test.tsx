// @vitest-environment jsdom
import { useState } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { ListInput } from '@/components/ui/list-input'

function Harness({ initial = [] }: { initial?: string[] }) {
  const [items, setItems] = useState<string[]>(initial)
  return (
    <div>
      <ListInput
        aria-label="Items"
        value={items}
        onChange={setItems}
        placeholder="devops, sre"
      />
      <output data-testid="items">{items.join('|')}</output>
    </div>
  )
}

describe('ListInput', () => {
  it('keeps commas and spaces while typing and parses items', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    const input = screen.getByLabelText('Items') as HTMLInputElement

    await user.type(input, 'devops, sre')

    expect(input.value).toBe('devops, sre')
    expect(screen.getByTestId('items').textContent).toBe('devops|sre')
  })

  it('keeps periods and other punctuation in the typed text', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    const input = screen.getByLabelText('Items') as HTMLInputElement

    await user.type(input, 'node.js, .net')

    expect(input.value).toBe('node.js, .net')
    expect(screen.getByTestId('items').textContent).toBe('node.js|.net')
  })

  it('allows a trailing separator without losing it while typing', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    const input = screen.getByLabelText('Items') as HTMLInputElement

    await user.type(input, 'aws, ')
    expect(input.value).toBe('aws, ')
    expect(screen.getByTestId('items').textContent).toBe('aws')
  })

  it('re-syncs when the value changes from outside', () => {
    function Controlled({ value }: { value: string[] }) {
      return <ListInput aria-label="Items" value={value} onChange={() => {}} />
    }
    const { rerender } = render(<Controlled value={['a', 'b']} />)
    const input = screen.getByLabelText('Items') as HTMLInputElement
    expect(input.value).toBe('a, b')

    rerender(<Controlled value={['c', 'd']} />)
    expect(input.value).toBe('c, d')
  })
})
