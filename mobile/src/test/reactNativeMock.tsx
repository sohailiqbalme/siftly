import type { ReactNode } from "react";

export const I18nManager = {
  isRTL: false,
  forceRTL(value: boolean) {
    I18nManager.isRTL = value;
  },
};

export const StyleSheet = {
  create<T extends Record<string, Record<string, unknown>>>(styles: T): T {
    return styles;
  },
};

export function SafeAreaView({
  children,
  style,
}: {
  children?: ReactNode;
  style?: Record<string, unknown>;
}) {
  return <div style={style}>{children}</div>;
}

export function View({
  children,
  style,
  accessibilityLabel,
}: {
  children?: ReactNode;
  style?: Record<string, unknown>;
  accessibilityLabel?: string;
}) {
  const dir = typeof style?.direction === "string" ? style.direction : "ltr";
  return (
    <div role="region" aria-label={accessibilityLabel ?? `direction-${dir}`} style={style}>
      {children}
    </div>
  );
}

export function Text({
  children,
  style,
  accessibilityLabel,
}: {
  children?: ReactNode;
  style?: Record<string, unknown>;
  accessibilityLabel?: string;
}) {
  return (
    <span style={style} aria-label={accessibilityLabel}>
      {children}
    </span>
  );
}

export function Pressable({
  children,
  onPress,
  accessibilityRole,
  accessibilityLabel,
  style,
}: {
  children?: ReactNode;
  onPress?: () => void;
  accessibilityRole?: string;
  accessibilityLabel?: string;
  style?: Record<string, unknown> | ((state: { pressed: boolean }) => unknown);
}) {
  const resolved = typeof style === "function" ? style({ pressed: false }) : style;
  const resolvedStyle = Array.isArray(resolved)
    ? Object.assign(
        {},
        ...resolved.filter(
          (entry): entry is Record<string, unknown> => typeof entry === "object" && entry !== null,
        ),
      )
    : (resolved as Record<string, unknown> | undefined);
  return (
    <button
      type="button"
      role={accessibilityRole}
      aria-label={accessibilityLabel}
      style={resolvedStyle}
      onClick={onPress}
    >
      {children}
    </button>
  );
}

export function TextInput({
  value,
  onChangeText,
  placeholder,
  accessibilityLabel,
  style,
}: {
  value?: string;
  onChangeText?: (text: string) => void;
  placeholder?: string;
  accessibilityLabel?: string;
  style?: Record<string, unknown>;
}) {
  return (
    <input
      type="text"
      aria-label={accessibilityLabel ?? placeholder}
      placeholder={placeholder}
      value={value ?? ""}
      style={style}
      onChange={(event) => onChangeText?.(event.target.value)}
    />
  );
}
