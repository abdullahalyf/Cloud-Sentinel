# Historical OR-3 screenshot evidence

These 22 synthetic-data screenshots are the original captures linked by [QA.md](../../QA.md), measured 7-8 December 2026 (Asia/Dhaka) against product SHA `4e48ca802bed99134683fa1e653a0a8cf6bb041d`. They were copied unchanged from the original local sessions on 2026-12-08T00:49:20+06:00. This publication is not a new product run and does not resolve DQA-06, DQA-13 or the original-fixture limits.

Every PNG was verified byte-for-byte against its original with Python `hashlib.sha256`. Source-session labels identify the original run, not a publicly accessible artifact store. No raw JSON, process logs, keys or generated credentials are published here. UI receiver labels are local fake receivers; incident/order data is synthetic.

Manual check: open a screenshot link in QA.md or this table in the PR Files view. To verify a downloaded file in PowerShell, run `Get-FileHash eval/evidence/or3/<filename>.png -Algorithm SHA256` and compare its hash below. The real-backend reproduction commands remain in QA.md; do not run them against production.

| Screenshot | SHA-256 | Original session |
|---|---|---|
| [fallback-DQA-01.png](fallback-DQA-01.png) | `9e0d878e95df2ec2ccc88a4d58f7ff5d7b994d79d65eca30363fcf86a67e7837` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [fallback-DQA-02.png](fallback-DQA-02.png) | `3b992b60827d0d106cb09c98000945797c3efd04d05dda171bfdcb2576356954` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [fallback-DQA-03.png](fallback-DQA-03.png) | `7f25c698bcb9158b06ff004fa5b9707024af47507eeae7a17542bcbab2c79773` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [fallback-DQA-04.png](fallback-DQA-04.png) | `19aa8b1da09f4c75ff9881e088c6a05ea219289263f1f3895b1cbd0437c422e6` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [fallback-DQA-05.png](fallback-DQA-05.png) | `cd611ea6eb26d8a79e0c5d28199622b9f7075c611bf6afc5cf94bed6792ef568` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [fallback-DQA-06.png](fallback-DQA-06.png) | `91848b54abf0b4a2668cde2741e1b8afde3b8e8fdb4f838e7a7c95ee45977683` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [fallback-DQA-07.png](fallback-DQA-07.png) | `31e94ec550fe0759f9b0680d4f1215381dc18bec52edb597a2586592877a1756` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [fallback-DQA-08.png](fallback-DQA-08.png) | `96dfc1ac6f5f3b6f295ebc3ad69607d6636307520a0ef4536e5548fa7f3d2bce` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [c3-DQA-09.png](c3-DQA-09.png) | `33d8689cfa3ebc5f1d7db6b07dd3c5c514bc16919748036224e4e1a7428dadcf` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [c3-DQA-10.png](c3-DQA-10.png) | `691ad978aa54a13034b244d39ae7be61e300998af6a93b9df6357b8857b21834` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [c3-DQA-11.png](c3-DQA-11.png) | `d5ac9fe5a7cccd3dbf6a78f44aaa0c85e92fad515db732f0ca713db8d90bd066` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [c3-DQA-12.png](c3-DQA-12.png) | `f48a14ce7c408cea7d9fa3b6d947fe591d9aad78fcce04066fcbcee0f361abfa` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [waking-DQA-13.png](waking-DQA-13.png) | `52c53592e49ea786f3c89cbed1a3b7c95100ccf794a6387ad0f63a052a99d241` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [auth-missing-DQA-14.png](auth-missing-DQA-14.png) | `16e80316fde83e853f1355f59e6fc20bc637215b17e5328480503e203f008364` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [auth-wrong-DQA-15.png](auth-wrong-DQA-15.png) | `16e80316fde83e853f1355f59e6fc20bc637215b17e5328480503e203f008364` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [auth-correct-DQA-16.png](auth-correct-DQA-16.png) | `2347cbde777db40a2c46f920e08ce40dc2c896dce2cc4852b2e00e94f8e47ded` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [c3-supported-DQA-17.png](c3-supported-DQA-17.png) | `0a41f4a5c737f5a385ec839c73faa5dd6fbbe0f055f29791df11630757065bf5` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [c3-supported-DQA-18.png](c3-supported-DQA-18.png) | `2fe2fda3a08add305ee9631f6320b6b9103d64e2b2dd4ba9d418eac77d1cbb2b` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [c3-supported-DQA-19.png](c3-supported-DQA-19.png) | `eec334971c6c442e9da6d3f05050d21d27f26832b8932618c6afe35d071a99f6` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [c3-supported-DQA-20.png](c3-supported-DQA-20.png) | `c043772bf4cc416a8710d29a478c639f3ab909f28fdd2720de62668de7697ef2` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [waking-503-DQA-21.png](waking-503-DQA-21.png) | `88ca0b44717138fbcc862c51812934f19cebc72f0144fe81bfe128d483899278` | `cloudsentinel-dashboard-qa-h_gwxc_l` |
| [alerts-disconnected-DQA-22.png](alerts-disconnected-DQA-22.png) | `ffd1c41ae66fbb3e2d930c1364a9d8fdefd802c6e8be615e9d3f7fc1772d3737` | `cloudsentinel-dashboard-qa-cwcfykkc` |
