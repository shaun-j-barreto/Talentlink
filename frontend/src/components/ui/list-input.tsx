import { useEffect, useRef, useState } from 'react'
import type { ComponentProps } from 'react'

import { parseList } from '@/lib/lists'
import { Input } from './input'

function sameItems(left: string[], right: string[]): boolean {
  return (
    left.length === right.length &&
    left.every((item, index) => item === right[index])
  )
}

type ListInputProps = Omit<ComponentProps<typeof Input>, 'value' | 'onChange'> & {
  value: string[]
  onChange: (items: string[]) => void
}

/**
 * Comma separated text input backed by a string array.
 *
 * The raw text is kept locally so separators and trailing spaces survive
 * while typing; the parent only receives the parsed array. The text is
 * re-synced when the array changes from outside (save, reset, reload).
 */
export function ListInput({ value, onChange, ...props }: ListInputProps) {
  const [text, setText] = useState(() => value.join(', '))
  const emitted = useRef(value)

  useEffect(() => {
    if (!sameItems(emitted.current, value)) {
      setText(value.join(', '))
    }
    emitted.current = value
  }, [value])

  return (
    <Input
      {...props}
      value={text}
      onChange={(event) => {
        const next = event.target.value
        setText(next)
        const items = parseList(next)
        emitted.current = items
        onChange(items)
      }}
    />
  )
}
