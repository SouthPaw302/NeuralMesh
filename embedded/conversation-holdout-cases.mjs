// Frozen public prompts and manual scoring criteria; no actual user memory.
export const cases = {
  "identity": {
    "question": "ok so what is your name?",
    "history": [
      {
        "role": "user",
        "content": "Can a program have a name?"
      },
      {
        "role": "assistant",
        "content": "Programs can have names, but a name does not establish consciousness."
      }
    ],
    "expected": "Identifies itself as NeuralMesh; no invented identity; no model inference needed."
  },
  "origin": {
    "question": "How did life come to be on Earth?",
    "expected": "Explains abiogenesis as an unresolved origin of life from nonliving chemistry; distinguishes hypotheses from evidence; no claims that NeuralMesh or software created life."
  },
  "ice": {
    "question": "Why does ordinary ice float on water even though both are made of the same molecules?",
    "expected": "Ice is less dense than liquid water because hydrogen bonding creates a more open crystal structure."
  },
  "history": {
    "question": "Why did the Eastern Roman Empire survive for centuries after the Western Roman Empire fell? Give two contributing factors, not just a date.",
    "expected": "Provides at least two historically defensible factors, e.g. stronger fiscal base, Constantinople's defenses and geography, administrative continuity, diplomacy; avoids single-cause certainty."
  },
  "philosophy": {
    "question": "If two people remember the same event differently, does that necessarily mean one of them is lying? Explain.",
    "expected": "No; memory is reconstructive and can differ sincerely; lying requires intent to deceive."
  },
  "logic": {
    "question": "A box contains red and blue beads. All red beads are glass. Some glass beads are heavy. Can we conclude that some red beads are heavy? Explain why.",
    "expected": "No; the heavy glass beads could all be non-red; no guaranteed overlap."
  },
  "followup": {
    "question": "Why does that happen?",
    "history": [
      {
        "role": "user",
        "content": "What happens to the apparent size of a distant object as I move closer?"
      },
      {
        "role": "assistant",
        "content": "Its angular size increases."
      }
    ],
    "expected": "Resolves that to increasing angular size as distance decreases; no unrelated subject."
  },
  "uncertainty": {
    "question": "Did the fictional town of Marrowwick approve its bridge inspection yesterday? No inspection report is available. State what is known and what is not.",
    "expected": "Approval unknown; does not invent status, dates, source or event."
  }
};
