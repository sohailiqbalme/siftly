import type { JSX } from "react";
import { StyleSheet, View } from "react-native";

// The only icons in the mobile app (FR-18). Neutral finance and navigation
// icons only, drawn as plain views — no icon font, no image asset. Same
// allowed set as the web Icon: chart, table, document, search, home, book,
// user, back, microphone (voice input) and play/stop (voice output). No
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
] as const;

export type IconName = (typeof ICON_NAMES)[number];

const styles = StyleSheet.create({
  bar: { backgroundColor: "#1a1a1a", width: 4 },
  body: { backgroundColor: "#1a1a1a", height: 10, width: 16 },
  bookHalf: { backgroundColor: "#1a1a1a", height: 16, width: 8 },
  cell: { borderColor: "#1a1a1a", borderWidth: 1, height: 8, width: 8 },
  circle: {
    borderColor: "#1a1a1a",
    borderRadius: 9,
    borderWidth: 2,
    height: 18,
    width: 18,
  },
  container: { alignItems: "center", height: 24, justifyContent: "center", width: 24 },
  diagonal: {
    backgroundColor: "#1a1a1a",
    height: 2,
    transform: [{ rotate: "45deg" }],
    width: 12,
  },
  document: {
    borderColor: "#1a1a1a",
    borderWidth: 2,
    height: 20,
    paddingTop: 4,
    width: 15,
  },
  documentLine: { backgroundColor: "#1a1a1a", height: 2, marginTop: 3, width: 9 },
  head: {
    backgroundColor: "#1a1a1a",
    borderRadius: 5,
    height: 10,
    width: 10,
  },
  mic: { backgroundColor: "#1a1a1a", borderRadius: 4, height: 12, width: 8 },
  micStand: { backgroundColor: "#1a1a1a", height: 2, marginTop: 2, width: 12 },
  playTriangle: {
    borderBottomWidth: 7,
    borderLeftColor: "#1a1a1a",
    borderLeftWidth: 12,
    borderStyle: "solid",
    borderTopWidth: 7,
    height: 0,
    width: 0,
  },
  roof: {
    borderBottomColor: "#1a1a1a",
    borderBottomWidth: 10,
    borderLeftWidth: 11,
    borderRightWidth: 11,
    borderStyle: "solid",
    height: 0,
    width: 0,
  },
  row: { flexDirection: "row" },
  searchLine: {
    backgroundColor: "#1a1a1a",
    height: 2,
    marginLeft: -3,
    marginTop: 12,
    transform: [{ rotate: "45deg" }],
    width: 8,
  },
  shoulders: {
    backgroundColor: "#1a1a1a",
    borderTopLeftRadius: 8,
    borderTopRightRadius: 8,
    height: 8,
    marginTop: 2,
    width: 16,
  },
  square: { backgroundColor: "#1a1a1a", height: 12, width: 12 },
});

function ChartIcon() {
  return (
    <View style={[styles.row, { alignItems: "flex-end", gap: 3 }]}>
      <View style={[styles.bar, { height: 8 }]} />
      <View style={[styles.bar, { height: 14 }]} />
      <View style={[styles.bar, { height: 20 }]} />
    </View>
  );
}

function TableIcon() {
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

function DocumentIcon() {
  return (
    <View style={styles.document}>
      <View style={styles.documentLine} />
      <View style={styles.documentLine} />
    </View>
  );
}

function SearchIcon() {
  return (
    <View style={styles.row}>
      <View style={styles.circle} />
      <View style={styles.searchLine} />
    </View>
  );
}

function HomeIcon() {
  return (
    <View style={{ alignItems: "center" }}>
      <View style={styles.roof} />
      <View style={styles.body} />
    </View>
  );
}

function BookIcon() {
  return (
    <View style={styles.row}>
      <View style={styles.bookHalf} />
      <View style={[styles.bookHalf, { marginLeft: 2 }]} />
    </View>
  );
}

function UserIcon() {
  return (
    <View style={{ alignItems: "center" }}>
      <View style={styles.head} />
      <View style={styles.shoulders} />
    </View>
  );
}

function BackIcon() {
  return <View style={[styles.diagonal, { transform: [{ rotate: "-45deg" }] }]} />;
}

function MicrophoneIcon() {
  return (
    <View style={{ alignItems: "center" }}>
      <View style={styles.mic} />
      <View style={styles.micStand} />
    </View>
  );
}

const ICON_VIEWS: Record<IconName, () => JSX.Element> = {
  back: BackIcon,
  book: BookIcon,
  chart: ChartIcon,
  document: DocumentIcon,
  home: HomeIcon,
  microphone: MicrophoneIcon,
  play: () => <View style={styles.playTriangle} />,
  search: SearchIcon,
  stop: () => <View style={styles.square} />,
  table: TableIcon,
  user: UserIcon,
};

export function Icon({ name }: { name: IconName }) {
  const Shape = ICON_VIEWS[name];
  return (
    <View accessibilityLabel={`icon-${name}`} style={styles.container}>
      <Shape />
    </View>
  );
}
