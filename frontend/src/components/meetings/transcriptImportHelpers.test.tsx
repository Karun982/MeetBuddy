import assert from "node:assert/strict";
import test from "node:test";
import { validateTranscriptFile } from "./CreateMeetingModal";
import { mergeParticipantNames } from "./ParticipantsInput";
import { formatProviderName } from "../transcription/formatters";

test("mergeParticipantNames deduplicates case-insensitively and splits commas/newlines", () => {
  const initial = ["Alex Rivera"];
  const merged = mergeParticipantNames(
    initial,
    "  Priya   Nair, alex rivera\nMarcus Lee ;  "
  );
  assert.deepEqual(merged, ["Alex Rivera", "Priya Nair", "Marcus Lee"]);
});

test("validateTranscriptFile accepts valid .txt, .vtt, and .json files and rejects invalid ones", () => {
  const validTxt = { name: "notes.txt", size: 256 } as File;
  const validVtt = { name: "CALL.VTT", size: 1024 } as File;
  const validJson = { name: "transcript.json", size: 512 } as File;

  assert.equal(validateTranscriptFile(validTxt), null);
  assert.equal(validateTranscriptFile(validVtt), null);
  assert.equal(validateTranscriptFile(validJson), null);

  const badExt = { name: "slides.pdf", size: 100 } as File;
  assert.match(validateTranscriptFile(badExt) ?? "", /Unsupported transcript file format/i);

  const emptyFile = { name: "empty.txt", size: 0 } as File;
  assert.match(validateTranscriptFile(emptyFile) ?? "", /empty/i);

  const hugeFile = { name: "huge.json", size: 11 * 1024 * 1024 } as File;
  assert.match(validateTranscriptFile(hugeFile) ?? "", /too large/i);
});

test("formatProviderName renders human-friendly labels for manual paste and file uploads", () => {
  assert.equal(formatProviderName("manual_paste"), "Pasted Transcript");
  assert.equal(formatProviderName("manual_upload"), "Uploaded Transcript");
  assert.equal(formatProviderName("groq"), "Groq Whisper");
  assert.equal(formatProviderName("assemblyai"), "AssemblyAI");
});
