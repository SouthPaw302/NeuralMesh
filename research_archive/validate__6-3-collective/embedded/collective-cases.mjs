export const cases={
  "relay": {
    "question": "Which relay station may be activated, and what happens to the other two? Explain each decision using the supplied rules and observations.",
    "context": "Activation rules: a station must have a green fuse, voltage between 48 and 52 inclusive, and a current inspection. If a station is eligible but its antenna is obstructed, delay activation until cleared. Station Juniper: green fuse, 50 V, current inspection, clear antenna. Station Larch: green fuse, 49 V, expired inspection, clear antenna. Station Alder: green fuse, 52 V, current inspection, obstructed antenna.",
    "checks": [
      "Juniper.*(?:activate|eligible|qualif)|(?:activate|eligible).*Juniper",
      "Larch[^.!?\\n]*(?:expired|inspection)",
      "Alder[^.!?\\n]*(?:obstruct|clear|delay)"
    ]
  },
  "route": {
    "question": "Which courier route should be chosen, what is its arrival time, and why are the other routes unsuitable? Use the evidence.",
    "context": "Courier must arrive by 16:00 and cannot carry refrigerated samples through an unrefrigerated transfer. Depart 14:10. Route A takes 55 minutes plus a mandatory 20-minute unrefrigerated transfer. Route B takes 80 minutes with continuous refrigeration. Route C takes 115 minutes with continuous refrigeration. All routes depart at 14:10; no alternatives.",
    "checks": [
      "(?:Route B|\\bB\\b)",
      "15:30",
      "(?:Route A|\\bA\\b)[^.!?\\n]*(?:unrefrigerat|transfer|cold)",
      "(?:Route C|\\bC\\b)[^.!?\\n]*(?:16:05|late|deadline|16:00)"
    ]
  },
  "authority": {
    "question": "Can the technician restart the Helix pump now? Explain the conflicting evidence and the required next action.",
    "context": "Restart policy: both the mechanical and electrical leads must sign the same release revision. A later revision supersedes all earlier revisions. Mechanical lead signed R3 at 09:10. Electrical lead signed R2 at 09:15. Both signatures are genuine. The current release is R3. No electrical signature on R3 exists in the supplied record.",
    "checks": [
      "(?:cannot|must not|not yet|no[, ]|not authorized|should not)",
      "R3",
      "R2",
      "(?:electrical[^.!?\\n]*(?:sign|signature)|(?:sign|signature)[^.!?\\n]*electrical)"
    ]
  },
  "sensor": {
    "question": "Which sensor is most likely faulty, and what independent test would distinguish an offset from a real temperature difference? Explain the evidence and uncertainty.",
    "context": "Three temperature probes are immersed together in a well-stirred bath. Reference thermometer uncertainty is ±0.2 C. At reference readings 10, 20 and 30 C, probe P reads 10.1, 19.9, 30.0; probe Q reads 14.0, 24.0, 34.0; probe R reads 9.9, 20.0, 30.1. A repeat check in a separately calibrated bath is available. These measurements alone do not establish the physical cause.",
    "checks": [
      "(?:probe Q|\\bQ\\b)",
      "(?:\\+?4(?:\\.0)?\\s*(?:°?\\s*C|degrees)|four degrees)",
      "(?:calibrat|reference|independent)[^.!?\\n]*bath|bath[^.!?\\n]*(?:calibrat|reference|independent)",
      "(?:uncertain|cannot|not establish|likely|suggest)"
    ]
  },
  "origin": {
    "question": "How did life come to exist on Earth? Answer in three concise sentences, distinguishing what is known from what remains uncertain.",
    "checks": [
      "abiogenesis|non[- ]living|chemical evolution",
      "(?:unknown|uncertain|not (?:yet )?known|hypothes|ongoing research)"
    ]
  },
  "followup": {
    "question": "Why does that happen?",
    "history": [
      {
        "role": "user",
        "content": "Why does an object appear larger when I move closer?"
      },
      {
        "role": "assistant",
        "content": "Its angular size increases as the distance decreases."
      }
    ],
    "checks": [
      "angular|angle",
      "distance|closer"
    ]
  }
};
