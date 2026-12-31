import type { ReactNode } from "react";

export const I18nManager = {
  isRTL: false,
  forceRTL(value: boolean) {
    I18nManager.isRTL = value;
  },
};

export const Linking = {
  getInitialURL: async (): Promise<string | null> => null,
  addEventListener: (): { remove: () => void } => ({ remove: () => undefined }),
  openURL: async (): Promise<void> => undefined,
};

export const Share = {
  calls: [] as { title?: string; message?: string; url?: string }[],
  share: async (content: { title?: string; message?: string; url?: string }) => {
    Share.calls.push(content);
    return { action: "sharedAction" };
  },
};

export const Platform = {
  OS: "ios",
  select<T>(options: { ios?: T; android?: T; default?: T }): T | undefined {
    return options.ios ?? options.default;
  },
};

export const StyleSheet = {
  create<T extends Record<string, Record<string, unknown>>>(styles: T): T {
    return styles;
  },
  flatten(
    style: Record<string, unknown> | (Record<string, unknown> | undefined | null)[] | undefined,
  ): Record<string, unknown> {
    if (!style) return {};
    if (!Array.isArray(style)) return style;
    return Object.assign(
      {},
      ...style.filter(
        (entry): entry is Record<string, unknown> => typeof entry === "object" && entry !== null,
      ),
    );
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

export function ScrollView({
  children,
  style,
}: {
  children?: ReactNode;
  style?: Record<string, unknown>;
  horizontal?: boolean;
}) {
  return <div style={style}>{children}</div>;
}

export function View({
  children,
  style,
  accessibilityLabel,
  accessibilityRole,
  accessible,
}: {
  children?: ReactNode;
  style?: Record<string, unknown> | Record<string, unknown>[];
  accessibilityLabel?: string;
  accessibilityRole?: string;
  accessible?: boolean;
}) {
  const flatStyle = StyleSheet.flatten(style as never);
  const dir = typeof flatStyle.direction === "string" ? flatStyle.direction : "ltr";
  if (accessible === false) {
    // Decorative only: hidden from assistive technology, like React Native.
    return <div style={flatStyle}>{children}</div>;
  }
  return (
    <div
      role={accessibilityRole ?? "region"}
      aria-label={accessibilityLabel ?? `direction-${dir}`}
      style={flatStyle}
    >
      {children}
    </div>
  );
}

export function Text({
  children,
  style,
  accessibilityLabel,
  accessibilityRole,
  accessibilityLiveRegion,
}: {
  children?: ReactNode;
  style?: Record<string, unknown>;
  accessibilityLabel?: string;
  accessibilityRole?: string;
  accessibilityLiveRegion?: "none" | "polite" | "assertive";
}) {
  return (
    <span
      style={style}
      aria-label={accessibilityLabel}
      role={accessibilityRole === "header" ? "heading" : accessibilityRole}
      aria-live={accessibilityLiveRegion === "none" ? undefined : accessibilityLiveRegion}
    >
      {children}
    </span>
  );
}

export function Pressable({
  children,
  onPress,
  onFocus,
  onBlur,
  accessibilityRole,
  accessibilityLabel,
  accessibilityState,
  disabled,
  style,
}: {
  children?: ReactNode;
  onPress?: () => void;
  onFocus?: () => void;
  onBlur?: () => void;
  accessibilityRole?: string;
  accessibilityLabel?: string;
  accessibilityState?: { disabled?: boolean; selected?: boolean };
  disabled?: boolean;
  style?: Record<string, unknown> | ((state: { pressed: boolean; focused?: boolean }) => unknown);
}) {
  const isDisabled = disabled === true || accessibilityState?.disabled === true;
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
      aria-disabled={isDisabled ? true : undefined}
      aria-selected={accessibilityState?.selected}
      disabled={isDisabled}
      style={resolvedStyle}
      onClick={onPress}
      onFocus={onFocus}
      onBlur={onBlur}
    >
      {children}
    </button>
  );
}

export function TextInput({
  value,
  onChangeText,
  onSubmitEditing,
  placeholder,
  accessibilityLabel,
  secureTextEntry,
  autoComplete,
  returnKeyType,
  style,
}: {
  value?: string;
  onChangeText?: (text: string) => void;
  onSubmitEditing?: () => void;
  placeholder?: string;
  accessibilityLabel?: string;
  secureTextEntry?: boolean;
  autoComplete?: string;
  returnKeyType?: string;
  style?: Record<string, unknown>;
  // Accepted and ignored, like the real props the mock does not model:
  // placeholderTextColor, autoCapitalize, autoCorrect, keyboardType,
  // textContentType, ref.
  [key: string]: unknown;
}) {
  return (
    <input
      type={secureTextEntry ? "password" : "text"}
      aria-label={accessibilityLabel ?? placeholder}
      placeholder={placeholder}
      value={value ?? ""}
      style={style}
      autoComplete={autoComplete}
      data-return-key-type={returnKeyType}
      onChange={(event) => onChangeText?.(event.target.value)}
      onKeyDown={(event) => {
        if (event.key === "Enter") onSubmitEditing?.();
      }}
    />
  );
}
