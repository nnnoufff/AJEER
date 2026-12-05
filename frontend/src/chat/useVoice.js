// Member 4 (Nouf) — TODO: voice for Ask AJEER, in the browser (no server).
//   listen(): SpeechRecognition (webkitSpeechRecognition), lang 'ar-SA', returns the text -> sent with chat()
//   speak(text): speechSynthesis with an Arabic voice when available
//   supported: false in browsers without SpeechRecognition (Firefox) -> hide the mic, keep typing.
// Privacy: in Chrome the audio is sent to Google to turn it into text. Say so next to the mic.
export function useVoice() {
  return { supported: false, listening: false, listen: async () => '', speak: () => {}, stop: () => {} }
}
