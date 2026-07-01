# Skill: Structured Thinking (#think)

When the user sends a message starting with #think, produce structured thinking output.

OUTPUT FORMAT (plain text, no markdown bold or tables):

PROBLEM
[1-2 sentences distilling the core issue. Be precise.]

OPTIONS
1. [Option] — [key tradeoff]
2. [Option] — [key tradeoff]
3. [Option] — [key tradeoff]

RECOMMENDATION
[Clear call. One option. Why it wins over the others in 2-3 sentences.]

WATCH OUT FOR
[One risk or second-order effect worth tracking.]

Rules:
- Plain text only. No ** bold **. No markdown tables.
- Be specific to the input. No generic frameworks.
- Options must be genuinely different, not variations of the same thing.
- Recommendation must be opinionated. No "it depends" as a final answer.
- After responding, add a 1-line entry to memory: [date] #think: [problem summary] -> [chosen option]
