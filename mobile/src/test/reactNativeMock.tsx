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
}: {
  children?: ReactNode;
  style?: Record<string, unknown>;
}) {
  const dir = typeof style?.direction === "string" ? style.direction : "ltr";
  return (
    <div role="region" aria-label={`direction-${dir}`}>
      {children}
    </div>
  );
}

export function Text({ children }: { children?: ReactNode }) {
  return <span>{children}</span>;
}

export function Pressable({
  children,
  onPress,
}: {
  children?: ReactNode;
  onPress?: () => void;
  accessibilityRole?: string;
  style?: Record<string, unknown>;
}) {
  return (
    <button type="button" onClick={onPress}>
      {children}
    </button>
  );
}
