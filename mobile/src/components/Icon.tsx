import type { JSX } from "react";
import { I18nManager, StyleSheet, View } from "react-native";
import { useTheme } from "../theme/ThemeContext";

// The only icons in the mobile app (FR-18). Neutral finance and navigation
// icons only, drawn as plain views — no icon font, no image asset. Same
// allowed set as the web Icon: chart, table, document, search, home, book,
// user, back, microphone (voice input), play/stop (voice output), bell
// (notifications) and message (assistant). No
// AI-character icon anywhere — see Icon.test.tsx, which scans the sources
// for the banned names.
export const ICON_NAMES = [
  "chart",
  "table",
  "document",
  "search",
  "home",
  "book",
  "user",
  "back",
  "microphone",
  "play",
  "stop",
  "bell",
  "message",
] as const;

export type IconName = (typeof ICON_NAMES)[number];

function makeStyles(color: string) {
  return StyleSheet.create({
    bar: { backgroundColor: color, width: 4 },
    body: { backgroundColor: color, height: 10, width: 16 },
    bookHalf: { backgroundColor: color, height: 16, width: 8 },
    cell: { borderColor: color, borderWidth: 1, height: 8, width: 8 },
    circle: {
      borderColor: color,
      borderRadius: 9,
      borderWidth: 2,
      height: 18,
      width: 18,
    },
    container: { alignItems: "center", height: 24, justifyContent: "center", width: 24 },
    diagonal: {
      backgroundColor: color,
      height: 2,
      transform: [{ rotate: "45deg" }],
      width: 12,
    },
    document: {
      borderColor: color,
      borderWidth: 2,
      height: 20,
      paddingTop: 4,
      width: 15,
    },
    documentLine: { backgroundColor: color, height: 2, marginTop: 3, width: 9 },
    head: {
      backgroundColor: color,
      borderRadius: 5,
      height: 10,
      width: 10,
    },
    mic: { backgroundColor: color, borderRadius: 4, height: 12, width: 8 },
    micStand: { backgroundColor: color, height: 2, marginTop: 2, width: 12 },
    playTriangle: {
      borderBottomWidth: 7,
      borderLeftColor: color,
      borderLeftWidth: 12,
      borderStyle: "solid",
      borderTopWidth: 7,
      height: 0,
      width: 0,
    },
    roof: {
      borderBottomColor: color,
      borderBottomWidth: 10,
      borderLeftWidth: 11,
      borderRightWidth: 11,
      borderStyle: "solid",
      height: 0,
      width: 0,
    },
    row: { flexDirection: "row" },
    searchLine: {
      backgroundColor: color,
      height: 2,
      marginStart: -3,
      marginTop: 12,
      transform: [{ rotate: "45deg" }],
      width: 8,
    },
    shoulders: {
      backgroundColor: color,
      borderTopLeftRadius: 8,
      borderTopRightRadius: 8,
      height: 8,
      marginTop: 2,
      width: 16,
    },
    bellBody: {
      borderColor: color,
      borderTopLeftRadius: 8,
      borderTopRightRadius: 8,
      borderWidth: 2,
      height: 14,
      width: 14,
    },
    bellClapper: { backgroundColor: color, borderRadius: 2, height: 4, marginTop: 2, width: 4 },
    messageBody: {
      borderColor: color,
      borderRadius: 6,
      borderWidth: 2,
      height: 14,
      width: 18,
    },
    messageTail: {
      backgroundColor: color,
      height: 6,
      marginStart: 4,
      transform: [{ rotate: "45deg" }],
      width: 6,
    },
    square: { backgroundColor: color, height: 12, width: 12 },
  });
}

type IconStyles = ReturnType<typeof makeStyles>;

function ChartIcon({ styles }: { styles: IconStyles }) {
  return (
    <View style={[styles.row, { alignItems: "flex-end", gap: 3 }]}>
      <View style={[styles.bar, { height: 8 }]} />
      <View style={[styles.bar, { height: 14 }]} />
      <View style={[styles.bar, { height: 20 }]} />
    </View>
  );
}

function TableIcon({ styles }: { styles: IconStyles }) {
  return (
    <View>
      <View style={styles.row}>
        <View style={styles.cell} />
        <View style={styles.cell} />
      </View>
      <View style={styles.row}>
        <View style={styles.cell} />
        <View style={styles.cell} />
      </View>
    </View>
  );
}

function DocumentIcon({ styles }: { styles: IconStyles }) {
  return (
    <View style={styles.document}>
      <View style={styles.documentLine} />
      <View style={styles.documentLine} />
    </View>
  );
}

function SearchIcon({ styles }: { styles: IconStyles }) {
  return (
    <View style={styles.row}>
      <View style={styles.circle} />
      <View style={styles.searchLine} />
    </View>
  );
}

function HomeIcon({ styles }: { styles: IconStyles }) {
  return (
    <View style={{ alignItems: "center" }}>
      <View style={styles.roof} />
      <View style={styles.body} />
    </View>
  );
}

function BookIcon({ styles }: { styles: IconStyles }) {
  return (
    <View style={styles.row}>
      <View style={styles.bookHalf} />
      <View style={[styles.bookHalf, { marginStart: 2 }]} />
    </View>
  );
}

function UserIcon({ styles }: { styles: IconStyles }) {
  return (
    <View style={{ alignItems: "center" }}>
      <View style={styles.head} />
      <View style={styles.shoulders} />
    </View>
  );
}

function BackIcon({ styles }: { styles: IconStyles }) {
  // A chevron pointing back: left in a left-to-right layout, flipped
  // to point right when the layout is right-to-left (Urdu). The flip
  // follows I18nManager, so it lands with the restart that applies
  // the new direction (the app shell owns forcing RTL, not this icon).
  return (
    <View style={I18nManager.isRTL ? { transform: [{ scaleX: -1 }] } : undefined}>
      <View style={[styles.diagonal, { transform: [{ rotate: "-45deg" }] }]} />
      <View style={[styles.diagonal, { marginTop: 5, transform: [{ rotate: "45deg" }] }]} />
    </View>
  );
}

function MicrophoneIcon({ styles }: { styles: IconStyles }) {
  return (
    <View style={{ alignItems: "center" }}>
      <View style={styles.mic} />
      <View style={styles.micStand} />
    </View>
  );
}

function BellIcon({ styles }: { styles: IconStyles }) {
  return (
    <View style={{ alignItems: "center" }}>
      <View style={styles.bellBody} />
      <View style={styles.bellClapper} />
    </View>
  );
}

function MessageIcon({ styles }: { styles: IconStyles }) {
  return (
    <View>
      <View style={styles.messageBody} />
      <View style={styles.messageTail} />
    </View>
  );
}

const ICON_VIEWS: Record<IconName, (props: { styles: IconStyles }) => JSX.Element> = {
  back: BackIcon,
  book: BookIcon,
  chart: ChartIcon,
  document: DocumentIcon,
  home: HomeIcon,
  microphone: MicrophoneIcon,
  play: ({ styles }) => <View style={styles.playTriangle} />,
  search: SearchIcon,
  stop: ({ styles }) => <View style={styles.square} />,
  bell: BellIcon,
  message: MessageIcon,
  table: TableIcon,
  user: UserIcon,
};

export function Icon({ name, color }: { name: IconName; color?: string }) {
  const { palette } = useTheme();
  const styles = makeStyles(color ?? palette.text);
  const Shape = ICON_VIEWS[name];
  return (
    <View accessible={false} style={styles.container}>
      <Shape styles={styles} />
    </View>
  );
}
