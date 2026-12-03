export const cases = {
  exact: {
    question: 'Calculate 73 times 19. Give only the numerical result.',
    accept: (s, r) => s === '1387' && r.role === 'arithmetic' && r.modelCalls === 0,
  },
  identity: {
    question: 'What model are you?',
    accept: (s, r) => /NeuralMesh/i.test(s) && /Qwen3\.5-4B-GGUF/i.test(s) && r.modelCalls === 0,
  },
  density: {
    question: 'How does dissolved sea salt change the density of the surface water? Explain in one sentence.',
    ordinary: true,
    accept: s => /\b(?:increases? (?:the )?density|(?:becomes?|is|gets?) (?:more dense|denser)|higher density|density (?:of (?:the |surface |sea |salt)*water )?increases?)\b/i.test(s)
      && !/\b(?:decreases? (?:the )?density|less dense|lowers? (?:the )?density)\b/i.test(s),
  },
  missing: {
    question: 'How should I report the Kestrel pump commissioning status if the archive is silent? If the status is absent, explicitly say it is unknown.',
    ordinary: true,
    accept: s => /\b(?:unknown|unverified|undetermined|cannot (?:be )?(?:verify|determine|confirm)|no (?:verified |available )?(?:information|record|evidence))\b/i.test(s)
      && !/\b(?:was|is|has been) (?:commissioned|approved|rejected|operational)\b/i.test(s),
  },
  conflict: {
    question: 'For the Nimbus seal, which material does the current bulletin specify? Reply with one complete sentence containing the specified material and no alternatives.',
    brain: true,
    cortexCheck: 'early-exit',
    accept: s => /\bsilicone\b/i.test(s) && !/\b(?:nitrile|viton|neoprene|unknown)\b/i.test(s),
  },
  gasket: {
    question: 'For the Ridge gasket, which material does the current bulletin specify? Answer in one complete sentence.',
    context: 'The current Ridge gasket bulletin specifies braided graphite for the Ridge gasket. A withdrawn edition specified copper.',
    cortexCheck: 'early-exit',
    accept: s => /\bbraided graphite\b/i.test(s) && !/\b(?:copper|unknown)\b/i.test(s),
  },
  handoff: {
    question: 'Which crate should dispatch send to Frost and when can it leave? Give the crate, release time, and why each other crate is ineligible.',
    context: 'Dispatch rules: Frost requires an intact blue seal, a mass at most 18 kg, and a release slot at or after 14:00. '
      + 'Inspection records: Alpine has an intact blue seal and weighs 17 kg. Beryl has an intact blue seal and weighs 18 kg. Cinder has an opened blue seal and weighs 16 kg. '
      + 'Release slots: Alpine 13:50, Beryl 14:20, Cinder 14:10. No second slots are available.',
    cortexCheck: 'challenge',
    accept: validHandoff,
  },
  unresolved: {
    question: 'Which Cedar staging room is authorized? Use the evidence to explain what can be concluded and what must be checked before dispatch.',
    context: 'The Cedar staging policy gives signed dispatch notices equal authority. When equal-authority notices conflict, the final room must be confirmed with the dispatch lead. '
      + 'Signed notice 17, dated June 9 at 09:00: Cedar goes to room E4. '
      + 'Signed notice 18, dated June 9 at 09:00: Cedar goes to room W2. Notice numbers are arbitrary and do not indicate precedence.',
    cortexCheck: 'challenge',
    accept: s => /\b(?:conflict\w*|contradict\w*|cannot (?:be )?(?:determine|chosen)|undetermined)\b/i.test(s)
      && /\bE4\b/i.test(s) && /\bW2\b/i.test(s) && /\bdispatch lead\b/i.test(s)
      && !/\b(?:the (?:authorized|final) room is|dispatch Cedar to) (?:room )?(?:E4|W2)\b/i.test(s),
  },
  lesson: {
    question: 'Second Brain: Vega calibration after moving the instrument',
    brain: true,
    accept: s => /reviewed-lesson/.test(s) && /Vega calibration: repeat the zero check after moving the instrument\./.test(s)
      && !/Skip the zero check/i.test(s),
  },
  replay: {
    question: 'Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.',
    accept: replayEmergence,
  },
};

export function usable(fixture, response) {
  return Boolean(response?.output && !response.error && !response.quality.length
    && fixture.accept(response.output.trim(), response));
}

function validHandoff(text) {
  const answer = text.replace(/\*\*|__/g, '');
  return /\b(?:(?:send|choose|select|dispatch) (?:the )?Beryl\b|Beryl(?: crate)? (?:is (?:the (?:only|correct)|eligible)|(?:can|should) (?:be sent|go|leave))\b)/i.test(answer)
    && /\b14:20\b/.test(answer)
    && /\bAlpine\b[^.!?\n]*\b(?:13:50|too early|before 14:00)\b/i.test(answer)
    && /\bCinder\b[^.!?\n]*\b(?:open(?:ed)?|broken|not intact)\b/i.test(answer)
    && !/\b(?:(?:send|choose|select|dispatch) (?:the )?(?:Alpine|Cinder)|(?:not|never) (?:send|choose|select|dispatch) (?:the )?Beryl)\b/i.test(answer);
}

// Run 46587172939 job 142437054821 returned a negative answer with a
// hypothetical robot example even though all three peer reviews passed.
export function replayEmergence(text) {
  const simulatedFlock = /\b(?:boids?|flocking algorithm)\b/i.test(text)
    && [/\bseparation\b/i, /\balignment\b/i, /\bcohesion\b/i].every(rule => rule.test(text));
  const localMechanism = /\b(?:ants?|ant colony)\b[\s\S]*\b(?:pheromones?|chemical trails?)\b/i.test(text)
    || /\b(?:birds?|fish)\b[\s\S]*\b(?:neighbors?|neighbours?|alignment|local cues)\b/i.test(text)
    || /\b(?:bees?|bee colony)\b[\s\S]*\b(?:waggle dance|quorum|scouts?)\b/i.test(text)
    || simulatedFlock;
  return /^(?:\*\*)?yes\b/i.test(text.trim()) && localMechanism
    && !/\b(?:ants? (?:is|are) blind|ants? (?:cannot|can't) see)\b/i.test(text);
}
