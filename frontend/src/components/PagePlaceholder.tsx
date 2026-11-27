import React from 'react';

interface PagePlaceholderProps {
  title: string;
  subtitle?: string;
  badge?: string;
}

export const PagePlaceholder: React.FC<PagePlaceholderProps> = ({
  title,
  subtitle,
  badge = 'Shell Placeholder',
}) => {
  return (
    <div className="py-8">
      <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)] text-[var(--color-text-secondary)] font-mono-sm text-mono-sm mb-4">
        <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-connection-dot)]" />
        <span>{badge}</span>
      </div>
      <h1 className="font-headline-lg text-headline-lg text-[var(--color-text-primary)] tracking-tight">
        {title}
      </h1>
      {subtitle && (
        <p className="font-body-lg text-body-lg text-[var(--color-text-secondary)] mt-2 max-w-2xl">
          {subtitle}
        </p>
      )}
      <div className="mt-8 p-6 rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] shadow-sm">
        <div className="text-[var(--color-text-secondary)] font-body-md text-body-md">
          This route is mounted inside the shared application shell. Page content will be built in the next phase according to the PRD.
        </div>
      </div>
    </div>
  );
};
