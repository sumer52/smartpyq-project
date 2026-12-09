# AI Repeat-Question Evaluation

- Pairs: 44 (dev 22 / test 22)
- Semantic model used for candidate features: `lsa-tfidf-svd-47`
- Held-out accuracy: 0.9545
- Repeat-vs-not precision/recall/F1: 1.0 / 0.9 / 0.9474

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| EXACT | 1.0 | 1.0 | 1.0 | 4 |
| NEAR_DUPLICATE | 1.0 | 0.8333 | 0.9091 | 6 |
| SAME_TOPIC | 0.8571 | 1.0 | 0.9231 | 6 |
| UNRELATED | 1.0 | 1.0 | 1.0 | 6 |

Held-out and dev failures:
- `test` gold **NEAR_DUPLICATE**, predicted **SAME_TOPIC** — Compare and contrast the benefits and drawbacks of watching … / Compare the advantages and disadvantages of watching televis…
- `dev` gold **NEAR_DUPLICATE**, predicted **SAME_TOPIC** — What impact does colonialism have on the characters' lives a… / How does colonialism affect the characters and the Malgudi s…
