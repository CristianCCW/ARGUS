# ARGUS interview practice

**Opening question** — Can the same number of probe readings produce a better map? Explain the six-coupon result in the README, then draw the path and explain why the answer changes when motion is expensive.

| Prompt | What to demonstrate |
|---|---|
| Why does a back-wall echo weaken? | A delamination can reflect energy before it reaches the back wall. Coupling and geometry can also reduce amplitude. Show why the calibration matters. |
| What would a Gaussian process add? | Draw the posterior mean and uncertainty between observations. Explain how a prior and a likelihood update a belief, then distinguish uncertainty sampling from following a predicted boundary. |
| Why use U-Net skip connections? | Trace the fine details from the encoder to the decoder. Explain how those features can also carry distracting texture. |
| Why can contrast win? | Inspect a missed weld indication. A local intensity difference can transfer better than learned background features. The exploratory comparison needs a fresh test. |
| Does a high ROC AUC guarantee recall? | No. Pick a threshold, count missed defects and false alarms, then explain why the threshold must be fixed before testing. |
| What is independent? | Split by physical part or film. Adjacent patches share texture. Five panels remain five specimens even with many windows. |
| What would change in the lab? | Log probe coordinates, repeat scans after recoupling, measure travel and dwell separately, and compare against an independently acquired reference. |

## Demonstrate ownership

Before an interview, annotate a commit with the decisions you made, the code or drafts AI helped produce, and the checks you personally repeated. Reproduce one result from raw inputs and explain one failed hypothesis without notes. Credit the data authors and existing methods. Only claim contributions you can demonstrate.
