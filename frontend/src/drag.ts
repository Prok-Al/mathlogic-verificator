import { useEffect, useRef, type RefObject } from 'react'
import type { Kind } from './syntax'
import type { Field, Place } from './tree'

interface Options {
  canvas: RefObject<HTMLElement | null>
  palette: RefObject<HTMLElement | null>
  legal: (kind: Kind, place: Place, moving?: string) => boolean
  onPick: (kind: Kind) => void
  onInsert: (kind: Kind, place: Place, index: number) => void
  onMove: (id: string, place: Place, index: number) => void
  onRemove: (id: string) => void
  onRefuse: (kind: Kind) => void
}

interface Drag {
  kind: Kind
  id?: string
  source: HTMLElement
  startX: number
  startY: number
  ghost?: HTMLElement
  offsetX: number
  offsetY: number
  target?: Place & { index: number }
}

const threshold = 5

function placeOf(list: HTMLElement): Place {
  return { owner: list.dataset.owner ?? '', field: list.dataset.field as Field }
}

/**
 * Drags blocks from the palette into the program and within it.
 *
 * Works on pointer events so the same code serves mouse and touch. While a
 * block is dragged, only the lists the language allows it in are offered,
 * and a line shows where it will land.
 */
export function useBlockDrag(options: Options) {
  const latest = useRef(options)
  latest.current = options
  useEffect(() => {
    let drag: Drag | null = null

    function begin(event: PointerEvent) {
      const { canvas, palette, legal } = latest.current
      const area = canvas.current
      if (!drag || !area) return
      const box = drag.source.getBoundingClientRect()
      const ghost = drag.source.cloneNode(true) as HTMLElement
      ghost.classList.add('ghost')
      ghost.classList.remove('sel')
      ghost.style.width = Math.min(box.width, 420) + 'px'
      document.body.appendChild(ghost)
      drag.ghost = ghost
      drag.offsetX = Math.min(event.clientX - box.left, 60)
      drag.offsetY = Math.min(event.clientY - box.top, 20)
      if (drag.id) drag.source.classList.add('drag-src')
      area.classList.add('dragging')
      palette.current?.classList.add('dragging')
      for (const list of area.querySelectorAll<HTMLElement>('.list'))
        if (legal(drag.kind, placeOf(list), drag.id)) list.classList.add('legal')
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur()
    }

    function clear() {
      const area = latest.current.canvas.current
      drag?.ghost?.remove()
      drag?.source.classList.remove('drag-src')
      document.getElementById('dropline')?.remove()
      area?.classList.remove('dragging')
      latest.current.palette.current?.classList.remove('dragging')
      area?.querySelectorAll('.list.legal').forEach((list) => list.classList.remove('legal'))
    }

    function down(event: PointerEvent) {
      const { canvas, palette } = latest.current
      const hit = event.target as HTMLElement
      const item = hit.closest<HTMLElement>('.pal-item')
      let source: HTMLElement | null = null
      if (item && palette.current?.contains(item)) source = item
      else if (canvas.current?.contains(hit)) {
        const handle =
          hit.closest('[data-grip]') ??
          (event.pointerType === 'mouse' && !hit.closest('.slot, select, button, .helper')
            ? hit.closest('.row, .chead, .fhead')
            : null)
        source = handle?.closest<HTMLElement>('.blk') ?? null
      }
      if (!source) return
      drag = {
        kind: (source.dataset.pal ?? source.dataset.kind) as Kind,
        id: source.dataset.id,
        source,
        startX: event.clientX,
        startY: event.clientY,
        offsetX: 0,
        offsetY: 0,
      }
    }

    function move(event: PointerEvent) {
      const area = latest.current.canvas.current
      if (!drag || !area) return
      if (!drag.ghost) {
        if (Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY) < threshold) return
        begin(event)
      }
      if (!drag.ghost) return
      event.preventDefault()
      drag.ghost.style.left = event.clientX - drag.offsetX + 'px'
      drag.ghost.style.top = event.clientY - drag.offsetY + 'px'
      let best: HTMLElement | null = null
      for (const list of area.querySelectorAll<HTMLElement>('.list.legal')) {
        const box = list.getBoundingClientRect()
        const inside =
          event.clientX >= box.left - 12 &&
          event.clientX <= box.right + 12 &&
          event.clientY >= box.top - 14 &&
          event.clientY <= box.bottom + 14
        if (inside && (!best || best.contains(list))) best = list
      }
      let line = document.getElementById('dropline')
      if (!best) {
        line?.remove()
        drag.target = undefined
        return
      }
      const blocks = Array.from(best.children).filter((child) => child.classList.contains('blk'))
      let index = blocks.findIndex((block) => {
        const box = block.getBoundingClientRect()
        return event.clientY < box.top + box.height / 2
      })
      if (index < 0) index = blocks.length
      const box = best.getBoundingClientRect()
      const frame = area.getBoundingClientRect()
      const y = !blocks.length
        ? box.top + 4
        : index < blocks.length
          ? blocks[index].getBoundingClientRect().top - 3
          : blocks[blocks.length - 1].getBoundingClientRect().bottom + 1
      if (!line) {
        line = document.createElement('div')
        line.id = 'dropline'
        line.className = 'dropline'
        area.appendChild(line)
      }
      line.style.top = y - frame.top + area.scrollTop + 'px'
      line.style.left = box.left - frame.left + area.scrollLeft + 'px'
      line.style.width = box.width + 'px'
      drag.target = { ...placeOf(best), index }
    }

    function up(event: PointerEvent) {
      const current = drag
      if (!current) return
      const { palette, onPick, onInsert, onMove, onRemove, onRefuse } = latest.current
      const active = !!current.ghost
      clear()
      drag = null
      if (!active) {
        if (!current.id) onPick(current.kind)
        return
      }
      const { target } = current
      if (target && current.id) onMove(current.id, target, target.index)
      else if (target) onInsert(current.kind, target, target.index)
      else if (!current.id) onRefuse(current.kind)
      else {
        const box = palette.current?.getBoundingClientRect()
        if (box && box.width && event.clientX < box.right) onRemove(current.id)
      }
    }

    function cancel() {
      clear()
      drag = null
    }

    document.addEventListener('pointerdown', down)
    document.addEventListener('pointermove', move, { passive: false })
    document.addEventListener('pointerup', up)
    document.addEventListener('pointercancel', cancel)
    return () => {
      cancel()
      document.removeEventListener('pointerdown', down)
      document.removeEventListener('pointermove', move)
      document.removeEventListener('pointerup', up)
      document.removeEventListener('pointercancel', cancel)
    }
  }, [])
}
