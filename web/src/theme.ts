import { createTheme, type CSSVariablesResolver, type MantineColorsTuple } from "@mantine/core";

// Shades around the existing accent (#176b78 at index 6) so Mantine's
// defaults keep the site's palette.
const accent: MantineColorsTuple = [
  "#e6f4f5", "#cce6e9", "#9dcdd3", "#6bb3bc", "#449ca7", "#2a8692", "#176b78", "#125963", "#0f4f58", "#0a3a41",
];

export const theme = createTheme({
  primaryColor: "accent",
  primaryShade: 6,
  colors: { accent },
  fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
  headings: { fontWeight: "650" },
  defaultRadius: "sm",
});

// Mantine's default dimmed grey falls short of 4.5:1 on white; use the site's muted ink.
export const cssVariablesResolver: CSSVariablesResolver = () => ({
  variables: {}, light: { "--mantine-color-dimmed": "#5b6b76" }, dark: {},
});
