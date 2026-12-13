import { requireNativeComponent, StyleSheet } from "react-native";

/**
 * A camera slot's processed video (boxes, warnings and sound made on the laptop). The native view
 * (android/.../ProcessedVideoView.kt) downloads the whole file once and plays it in a loop.
 */
const DAProcessedVideo = requireNativeComponent("DAProcessedVideo");

/** A slot's processed video, downloaded once and played by the native view. */
export function ProcessedVideo({ url }) {
  return <DAProcessedVideo url={url} style={StyleSheet.absoluteFill} />;
}
