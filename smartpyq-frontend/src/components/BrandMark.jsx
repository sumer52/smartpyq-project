export default function BrandMark({ size = 40, className = '', alt = '', lazy = false }) {
  return <img src="/logo-mark.webp" alt={alt} width={size} height={size}
    loading={lazy ? 'lazy' : undefined} decoding="async"
    className={`brand-mark ${className}`} />;
}
