export default function ErrorMessage({ text }: { text: string }) {
  return (
    <div
      style={{
        padding: 16,
        background: 'var(--color-error-bg)',
        color: 'var(--color-error-text)',
        borderRadius: 8,
        border: '1px solid var(--color-error-border)',
      }}
    >
      {text}
    </div>
  );
}
