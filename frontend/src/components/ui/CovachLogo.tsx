import React from 'react';

interface CovachLogoProps {
  size?: number;
  showWordmark?: boolean;
  className?: string;
}

export const CovachLogo: React.FC<CovachLogoProps> = ({
  size = 28,
  showWordmark = true,
  className = '',
}) => {
  return (
    <div className={`inline-flex items-center gap-2.5 select-none ${className}`}>
      <img
        src="/brand/covach-emblem.png"
        alt="COVACH logo"
        width={size}
        height={size}
        style={{ width: size, height: size }}
        className="shrink-0 rounded-xl object-contain"
      />
      {showWordmark && (
        <span className="text-[15px] font-bold tracking-tight text-zinc-900 dark:text-zinc-100">
          COVACH
        </span>
      )}
    </div>
  );
};
