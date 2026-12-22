# Asimov's Laws of Robotics

## Robot-first context
Isaac Asimov introduced the Three Laws in the 1942 story “Runaround”. They were fictional rules embedded in the positronic brains of his robots. He wrote extensively about robots and also explored AI and computers, but the famous laws are specifically Laws of Robotics—not a modern AI-governance standard.

## Three Laws
1. **First:** A robot may not injure a human being or, through inaction, allow a human being to come to harm.
2. **Second:** A robot must obey orders given by human beings except where those orders conflict with the First Law.
3. **Third:** A robot must protect its own existence as long as that does not conflict with the First or Second Law.
The order is hierarchical: First outranks Second; Second outranks Third.

## Zeroth Law
In later fiction, Asimov added: **A robot may not harm humanity, or, through inaction, allow humanity to come to harm.** It outranks the other laws in the fictional hierarchy, but raises hard questions about who defines humanity's interests and protects individual rights.

## Why they are not enough for real AI or robots
- “Harm”, “human”, “order” and “humanity” are ambiguous and difficult to translate into precise machine rules.
- Sensors and models have incomplete knowledge and can miss hazards or context.
- Duties can conflict; preventing one harm can cause another.
- Software can cause indirect harm without a physical robot body.
- Designers, deployers, operators and institutions remain accountable.
- Fictional laws do not replace risk assessment, testing, monitoring, emergency stops or enforceable operating limits.

## Practical engineering translation
| Theme | Real-world control |
|---|---|
| Prevent injury | Risk assessment, guarded workspaces, force/speed limits, collision detection, safe stopping and validated operating envelopes |
| Handle instructions | Authentication, authorization, command validation, priority rules and safe refusal of unsafe commands |
| Protect equipment | Fault detection, thermal/electrical protection, controlled shutdown and safe recovery—subordinate to human safety |
| Protect society | Privacy, cybersecurity, accessibility, human oversight and incident reporting |

Follow applicable robotics standards and local regulations. This educational note does not certify compliance. Asimov-Meter records sourced impact observations; it does not score companies as ethical or claim that they implement these fictional laws.

## References
- Asimov, “Runaround” (1942), later collected in *I, Robot*.
- [AAAI workshop paper](https://new.aaai.org/Papers/Workshops/2007/WS-07-07/WS07-07-003.pdf)
- [Roboethics review](https://pmc.ncbi.nlm.nih.gov/articles/PMC8572833/)
- [IEEE Spectrum: Asimov's Laws need an update for AI](https://spectrum.ieee.org/isaac-asimov-robotics)