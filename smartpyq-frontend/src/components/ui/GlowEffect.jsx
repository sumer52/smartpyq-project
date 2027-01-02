/**
 * Static isolated accent with CSS hover feedback. The former mouse-move
 * handler caused a React render for every pointer event and painted a
 * changing radial gradient. Keep the visual accent without the tracking.
 */
export default function GlowEffect({ children, className = '', color = 'rgba(200,180,142,0.12)', size = 300 }) {
  return (
    <div className={'relative sp-glow ' + className} style={{ '--sp-glow-color': color, '--sp-glow-size': size + 'px' }}>
      <span className="sp-glow__accent" aria-hidden="true" />
      {children}
    </div>
  );
}
