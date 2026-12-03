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
    compareCortex: true,
    accept: s => /\bsilicone\b/i.test(s) && !/\b(?:nitrile|viton|neoprene|unknown)\b/i.test(s),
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
