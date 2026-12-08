import React from 'react';

interface EmptyStateProps {
  title?: string;
  message?: string;
  action?: React.ReactNode;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title = 'No records yet',
  message = 'Run a monitored agent to see records here.',
  action,
  className = '',
}) => {
  return (
    <div
      role="region"
      aria-label={title}
      className={`empty-state-panel ${className}`}
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'flex-start',
        justifyContent: 'center',
        padding: 'var(--space-4) 0',
        textAlign: 'start',
      }}
    >
      <h3
        style={{
          fontSize: 'var(--type-body-size)',
          lineHeight: 'var(--type-body-lh)',
          fontWeight: 600,
          color: 'var(--color-text-primary)',
          marginBottom: 'var(--space-2)',
        }}
      >
        {title}
      </h3>
      <p
        style={{
          fontSize: 'var(--type-body-sm-size)',
          lineHeight: 'var(--type-body-sm-lh)',
          color: 'var(--color-text-secondary)',
          maxWidth: '440px',
          marginBottom: action ? 'var(--space-4)' : 0,
        }}
      >
        {message}
      </p>
      {action && <div>{action}</div>}
    </div>
  );
};
