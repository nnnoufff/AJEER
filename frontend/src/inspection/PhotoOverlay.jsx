// Member 1 — a photo with damage boxes drawn on it. bbox is [x1, y1, x2, y2] in the photo's pixels
// (after EXIF rotation, like the browser shows it), so the SVG uses the image's natural size as viewBox.
import { useState } from 'react'
import { Icon } from '../ui/index.js'

// boxes: [{ id, bbox, tone: 'bad' | 'warn' | 'old', label }]
export default function PhotoOverlay({ src, alt, boxes = [], selected, onSelect, tag, fallback = 'الصورة غير متاحة هنا', path }) {
  const [size, setSize] = useState(null)
  const [failed, setFailed] = useState(false)

  if (!src || failed) {
    return (
      <div className="ins-photo ins-photo-empty" role="img" aria-label={alt}>
        <span>{fallback}</span>
        {path && <code dir="ltr">{path}</code>}
        {tag && <span className="ins-photo-tag">{tag}</span>}
      </div>
    )
  }

  return (
    <div className="ins-photo">
      <div className="ins-photo-in">
        <img
          src={src}
          alt={alt}
          onLoad={(e) => setSize([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])}
          onError={() => setFailed(true)}
        />
        {size && boxes.length > 0 && (
          <svg viewBox={`0 0 ${size[0]} ${size[1]}`} preserveAspectRatio="none" className="ins-boxes" aria-hidden={!onSelect}>
            {boxes.map((b) => {
              const [x1, y1, x2, y2] = b.bbox
              const r = Math.max(4, size[0] / 160)
              return (
                <g key={b.id} className={`ins-box ${b.tone} ${selected === b.id ? 'on' : ''}`} onClick={onSelect ? () => onSelect(b.id) : undefined}>
                  <rect x={x1} y={y1} width={x2 - x1} height={y2 - y1} rx={r} vectorEffect="non-scaling-stroke">
                    <title>{b.label}</title>
                  </rect>
                </g>
              )
            })}
          </svg>
        )}
      </div>
      {tag && <span className="ins-photo-tag">{Icon.lock} {tag}</span>}
    </div>
  )
}
