export function PlaceholderPage({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="glass-card flex min-h-[320px] flex-col items-center justify-center p-12 text-center">
      <h2 className="font-heading text-xl font-semibold text-text-primary">
        {title}
      </h2>
      <p className="mt-2 max-w-md text-sm text-text-muted">{description}</p>
    </div>
  );
}
