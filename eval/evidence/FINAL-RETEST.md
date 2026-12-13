# Final retest evidence — 8–9 December 2026

Prepared 2026-12-09T00:26:19+06:00 (Asia/Dhaka). All application data is synthetic. [Release verdict and commands](../RELEASE-CHECK.md) distinguish local source, hosted runtime, original runner mistakes, corrected runs and the explicitly pending AL-F4/Cost & ROI scope. Git SHA and runner hashes are recorded in the corresponding JSON; no deployed Git SHA is inferred from a local checkout or asset name.

Canonical checks: local 7 PASS (5 requested + 2 dependencies); corrected hosted 28 PASS; final phone 8 PASS. The initial hosted 24 PASS/4 FAIL and the earlier 8-PASS phone capture remain original observations, not extra independent coverage. The first later cleanup snapshot is dirty; the final explicit UI Reset has two clean snapshots. See the report for attribution limits.

PNG hashes use exact bytes. JSON SHA-256 normalizes physical CRLF to LF so a Git checkout's line-ending conversion does not invalidate content checks. The byte counts below are original capture sizes and can differ for JSON after checkout. Screenshots are not edited. Runtime DBs/logs, ephemeral keys, .env and raw auth headers are not committed.

| Artifact | Captured bytes | SHA-256 (PNG exact; JSON LF normalized) |
|---|---:|---|
| [final-context.json](final-context.json) | 2836 | `90a0e939930b0fba7e86b02c8053a0fbb8ab10c9e8dea83fb4559f6f93dc2c7b` |
| [final-cleanup.json](final-cleanup.json) | 1122 | `1c1246fef5393dd0d8d4fa94d040ca2941c0791bb38a13c8f2c169a57dfd845d` |
| [final-cleanup-recheck.json](final-cleanup-recheck.json) | 6096 | `2970e9e00c2f131db94fe9371f1863dd7790ac70c9cebdbb6fe5b06ae14811d8` |
| [final-cleanup-reset.png](final-cleanup-reset.png) | 141076 | `440f28d7224c023e3e14afa64c3a01180fc21988f16fd14b5beda81adc9f727e` |
| [final-local/c3-DQA-09.png](final-local/c3-DQA-09.png) | 77367 | `9a5eb7e6ec4b6be9014f9b8d13bdf05c630aa325f8d61b0cb6bf56cd82051549` |
| [final-local/c3-DQA-10.png](final-local/c3-DQA-10.png) | 261166 | `9722ee09cfb866fc9945147af4d442bf6f7009c3a16e4ccd23befec89f4fce8a` |
| [final-local/c3-DQA-11.png](final-local/c3-DQA-11.png) | 267986 | `aa732386af8a6b80e551a951889c907d5e36675b8fd86c22ca63668c9ce62a7a` |
| [final-local/c3-DQA-12.png](final-local/c3-DQA-12.png) | 269329 | `9451b533812d0544959218bb96e29e23f3f602c534b60c1b5db9b1f7fa89f4a5` |
| [final-local/c3-results.json](final-local/c3-results.json) | 24026 | `c82b228a053009b4e61db42f687dbdc0cf3a24d78905bea81e802e33d9f63b57` |
| [final-local/fallback-DQA-06.png](final-local/fallback-DQA-06.png) | 258386 | `fd653e8354b99733f7c1c375934142bb07f01d704822f7f3510d3606b5f9aeda` |
| [final-local/fallback-DQA-07.png](final-local/fallback-DQA-07.png) | 143926 | `d1ef8cf7091ec7c9d0bfc693ae8afc4b1df426a07f135484710b7d9c0b7ac913` |
| [final-local/fallback-results.json](final-local/fallback-results.json) | 26915 | `a319169c2a9fcd097f8518ed47ebe5b96404d7145004618c71716963bb035904` |
| [final-local/parity-samples.json](final-local/parity-samples.json) | 1905 | `76f7688a95213b777141e8067ec601de9f7771492bfc1f58eabfa2009595cf84` |
| [final-local/session.json](final-local/session.json) | 3923 | `1b6e136a04abd19d6f8c578769c915ca554f0b732159850f44800281cd9fb258` |
| [final-local/waking-DQA-13.png](final-local/waking-DQA-13.png) | 36213 | `27cb8237ea2cb953480629b3b21aaedf55fa375f75348c44850736f578c23d4f` |
| [final-local/waking-results.json](final-local/waking-results.json) | 961 | `c5b9c20f4ee2c0b1f61751c5169e86a2da26c5bc5086053b7243e59ac029220f` |
| [final-live/1280-dark-breaker.png](final-live/1280-dark-breaker.png) | 143083 | `d054f9eac99a75218e203aba555b53bde686f3987c3cd0b0e6ae614b73027d9e` |
| [final-live/1280-dark-complete.png](final-live/1280-dark-complete.png) | 125007 | `3f51eeda6b8ebde6fa984ea3b095d970c607a3d5665ec3ccf9b1c71d537f4e05` |
| [final-live/1280-dark-human-fix.png](final-live/1280-dark-human-fix.png) | 161733 | `b71faef85123cad0480d659046800f3aa586cae00aabe145e703380c47849173` |
| [final-live/1280-dark-load.png](final-live/1280-dark-load.png) | 50173 | `d785b946c86f6ea49bd21267657519b34f86f254d42c914ff3ba57ca2a06177e` |
| [final-live/1280-dark-reset.png](final-live/1280-dark-reset.png) | 116804 | `bcbc3a38fe0965635673e39dac039d145340e17e39100bb5a8874a4b8e30ef42` |
| [final-live/1280-dark-review.png](final-live/1280-dark-review.png) | 114700 | `d010c7b058f024f1c6989c983ff04af6f48c9a5b66c8a903e62ab1f0fdb787e9` |
| [final-live/1280-dark-start-loop.png](final-live/1280-dark-start-loop.png) | 136837 | `93dbea8533b76a8652472cbf5b5145f5ae40c6dec406f8b8b7de10d3e6ed6544` |
| [final-live/1280-light-breaker.png](final-live/1280-light-breaker.png) | 138343 | `6880da10c24aa80cbdaecdd8ec77f3ffe7e07b0df2dc68b085b0c630440063d6` |
| [final-live/1280-light-complete.png](final-live/1280-light-complete.png) | 119398 | `4e1979d73da2c1e730e180656ff3b433d06fd2a0d75cbf6b2aa0ebac2ea4cc64` |
| [final-live/1280-light-human-fix.png](final-live/1280-light-human-fix.png) | 164733 | `7c0b55367d32fc814064f8adab689598dd0986ec6ec3cbd1279feb1c4ae0eabd` |
| [final-live/1280-light-load.png](final-live/1280-light-load.png) | 48084 | `071089ebdd324e23061e1893e2782f0fdb515a5eabc996f0e8b0d537779cfcb0` |
| [final-live/1280-light-reset.png](final-live/1280-light-reset.png) | 114419 | `ace907c521cd809397e83b6b5e7eae5232ae6b8288ce3628d420ded39b8697bf` |
| [final-live/1280-light-review.png](final-live/1280-light-review.png) | 158334 | `37026fa87e6181896952e3e4ab5a7ec9f2658948121598da06ea79c74d75941a` |
| [final-live/1280-light-start-loop.png](final-live/1280-light-start-loop.png) | 122913 | `9c827642e82a88c0ea98787aa5d4f93713259d3e2b354c6876c7442568ad55f6` |
| [final-live/375-dark-breaker.png](final-live/375-dark-breaker.png) | 53636 | `b38c78bdc1bef09db8c0269622d3570b0513237473166e7b4abb2923b90ee6ac` |
| [final-live/375-dark-complete.png](final-live/375-dark-complete.png) | 56428 | `a68ec82734d1125cff10ebe888b14bafc4ab7af05d24f9c9ece177f027a052ee` |
| [final-live/375-dark-human-fix.png](final-live/375-dark-human-fix.png) | 62883 | `eb415f20951b5b41cdae9a2ca0e214ee6a48be1ed67605de6ca799e510fe8a8c` |
| [final-live/375-dark-load.png](final-live/375-dark-load.png) | 24301 | `73a944013e041b807853ec3a6da26b8a8c83fd4b844ccf835f79b30722dfc1f5` |
| [final-live/375-dark-reset.png](final-live/375-dark-reset.png) | 53904 | `6f834c82666c715873a34f2d955820ef75eb716762c35fd7ada61b5a9ab344c7` |
| [final-live/375-dark-review.png](final-live/375-dark-review.png) | 58269 | `0bee6060c0bdef030f9b100f6e525e7eb2519522aebebed9f28704fee1c6e880` |
| [final-live/375-dark-start-loop.png](final-live/375-dark-start-loop.png) | 50815 | `a3a9c6fb0f921b2b63093f491cdf2d5f9eff02e5f2dd431c750e3f6b9f127598` |
| [final-live/375-light-breaker.png](final-live/375-light-breaker.png) | 53433 | `667e1d507c95556a812e629433d11ae72bc37e731aa4d54973b9439bf4b3be18` |
| [final-live/375-light-complete.png](final-live/375-light-complete.png) | 53709 | `b2a58db9e1164347781c4529b1c3e92909865ed14e9d0c54a781ce9613c7bec5` |
| [final-live/375-light-human-fix.png](final-live/375-light-human-fix.png) | 62031 | `fac873d8db779158ce5e47bdbc7c518bbe341c5e232bb09b2d64fd47248c8da9` |
| [final-live/375-light-load.png](final-live/375-light-load.png) | 23803 | `6adaf00ae0e18b3e7cb6cdccd4b39d986a600b2a637dfa2421bf5cb55fbededd` |
| [final-live/375-light-reset.png](final-live/375-light-reset.png) | 52396 | `5600056809b15808ce391a5d714f0c463ab5983008510190bbbd008ef0ef4c92` |
| [final-live/375-light-review.png](final-live/375-light-review.png) | 57537 | `af148100c51d47892d61912e0c78abe4b4ad3b3effee5547d77b0d188f495fe5` |
| [final-live/375-light-start-loop.png](final-live/375-light-start-loop.png) | 50426 | `3bded8010e2cf31e7031a43b43ea09ba7042a27ecc5dd3e6cd466e5970dee7e1` |
| [final-live/results.json](final-live/results.json) | 25540 | `d95d0d7886d1cc7d5538747618bfc4f2e5e48ff04ea8812057002761172d1a60` |
| [final-live-recheck/1280-dark-breaker.png](final-live-recheck/1280-dark-breaker.png) | 136989 | `26e26697d9b309e6ae44cf3d53ffc3594e05559a7dd7a9273a92389e8ff66206` |
| [final-live-recheck/1280-dark-complete.png](final-live-recheck/1280-dark-complete.png) | 124815 | `76302ef2ca8260dee31a3a30f3602436785b1447e9ddf83d30089a6e25242a3a` |
| [final-live-recheck/1280-dark-human-fix.png](final-live-recheck/1280-dark-human-fix.png) | 154190 | `bb0bdba029588e6fb45af3ff134f26cd76ddcd17d53baab77b191165d2475779` |
| [final-live-recheck/1280-dark-load.png](final-live-recheck/1280-dark-load.png) | 127666 | `9d2bbde06032bcd3ef62dd68e233e9d13bf78be8041cf5253c64dd9f82ee3e81` |
| [final-live-recheck/1280-dark-reset.png](final-live-recheck/1280-dark-reset.png) | 119037 | `afc50848292c5ad3992a246c48467824a28b12110311219c3028e61a77c08b39` |
| [final-live-recheck/1280-dark-review.png](final-live-recheck/1280-dark-review.png) | 114674 | `85f5bd9d55cdb9bba4ebcf7fb3577ad2776339b3e8cae80cea1bb468628c6028` |
| [final-live-recheck/1280-dark-start-loop.png](final-live-recheck/1280-dark-start-loop.png) | 140265 | `2270dfecddcea1664270383af2b35d732338fa6d659d05b7895dee53a9ff6de0` |
| [final-live-recheck/1280-light-breaker.png](final-live-recheck/1280-light-breaker.png) | 141961 | `d4f62488be4853212638880fee5984bb17e7e917b1421daa5e8aba00d598be7f` |
| [final-live-recheck/1280-light-complete.png](final-live-recheck/1280-light-complete.png) | 123546 | `8ddc1437865b0d5a85199dac99cc3a43f4ebce2e78ffdc10cc7dfcf5ad37c0b1` |
| [final-live-recheck/1280-light-human-fix.png](final-live-recheck/1280-light-human-fix.png) | 153573 | `1cf84d404e103e9757833abe4ba38d5fbd856ad6529e14e22ca81aa4e341f243` |
| [final-live-recheck/1280-light-load.png](final-live-recheck/1280-light-load.png) | 49407 | `d0dec44f66dc91c52537af46b617e84d8ce749b54f8740ca0c5879ac19721bf0` |
| [final-live-recheck/1280-light-reset.png](final-live-recheck/1280-light-reset.png) | 118348 | `307bced740e7f41ad0fa041db8ea495332f47055abfc0e76f15c907a0281391e` |
| [final-live-recheck/1280-light-review.png](final-live-recheck/1280-light-review.png) | 113677 | `508234fc0d2108be5b39241920986fd1560af73d9006e66bd836c70afe80cad5` |
| [final-live-recheck/1280-light-start-loop.png](final-live-recheck/1280-light-start-loop.png) | 136551 | `57d4a71f98d16045498527b4a8cc9a1c6010aa709d584e9ff12666793fdebbce` |
| [final-live-recheck/375-dark-breaker.png](final-live-recheck/375-dark-breaker.png) | 53822 | `8471b5ea7d27400fe92b9e9a399f2a3dcd2538c819d0ad49c42302235385812c` |
| [final-live-recheck/375-dark-complete.png](final-live-recheck/375-dark-complete.png) | 59307 | `0d1011b87c28221e542e17defb59c02d600845f4049c5e1b6f13c75515139058` |
| [final-live-recheck/375-dark-human-fix.png](final-live-recheck/375-dark-human-fix.png) | 56313 | `ceef18c1a3a1fe203dcd677d4b1d697a2bfb108a861fe83cb3a138953097386a` |
| [final-live-recheck/375-dark-load.png](final-live-recheck/375-dark-load.png) | 24250 | `db5d7a7fbf811289d3708ba40b643d1e3ab8cdee5901ef6fe4a1cf83af103cc8` |
| [final-live-recheck/375-dark-reset.png](final-live-recheck/375-dark-reset.png) | 57941 | `d71fedbd99d49c8c6d6cb6e11c28e8ff213f30f5d416eb2f7f221c8b2c9407b3` |
| [final-live-recheck/375-dark-review.png](final-live-recheck/375-dark-review.png) | 60349 | `31adcec799e7867a3852f6da84ea930f5ed9fa70454791c7d596e9f9508a7649` |
| [final-live-recheck/375-dark-start-loop.png](final-live-recheck/375-dark-start-loop.png) | 53730 | `eced0ece47fafaf297ad1dd9de74813a2c9f27a31fe49a6c4248abe46bce406a` |
| [final-live-recheck/375-light-breaker.png](final-live-recheck/375-light-breaker.png) | 53731 | `a3ea78cfa068fdea0da2e54e3bb9f296a86084f8b9bd4f969a6fc941eeaa4f39` |
| [final-live-recheck/375-light-complete.png](final-live-recheck/375-light-complete.png) | 58298 | `37d7b5d0a71820d738bfd9d69cce944ff4ecc8d0c27be79347db03c6dd2209ff` |
| [final-live-recheck/375-light-human-fix.png](final-live-recheck/375-light-human-fix.png) | 56884 | `f516968afb6fe1647bcb5fc3de903a952b8364d334f6a57c1f6b3bed4074df8e` |
| [final-live-recheck/375-light-load.png](final-live-recheck/375-light-load.png) | 51943 | `3df74dab8b5950bbf8395e800e6bbce079eab43063cb9c3232661537e22035a3` |
| [final-live-recheck/375-light-reset.png](final-live-recheck/375-light-reset.png) | 57591 | `16e28cc15f1314912883662709dc33375239aa71a9e1a442a3926cc9022abe93` |
| [final-live-recheck/375-light-review.png](final-live-recheck/375-light-review.png) | 59449 | `90db09936943b18c697568f765539ea69dec9b2042263f6376b6b5b344ea303f` |
| [final-live-recheck/375-light-start-loop.png](final-live-recheck/375-light-start-loop.png) | 53075 | `0dd20eba077dfa678a05b8f5af902bdab0532c5536170ce1cfaa5a3734bbd974` |
| [final-live-recheck/results.json](final-live-recheck/results.json) | 26286 | `304ac721eacec71bcf42b4ee8951e43467ca09aae6880cc72e2b7cca3e444f15` |
| [final-phone/375-dark-responsive-layout-expanded.png](final-phone/375-dark-responsive-layout-expanded.png) | 54326 | `deb3c948586a7a28c6636bd0fe13e70183ee63aac9f9dbe20bbfa9e6a8d9ce1d` |
| [final-phone/375-dark-responsive-layout.png](final-phone/375-dark-responsive-layout.png) | 54313 | `89ecf87d6ee3f7f9fcc580e55b08c7c95031cdacd063c960a75163b92fee824f` |
| [final-phone/375-dark-responsive-reset.png](final-phone/375-dark-responsive-reset.png) | 54296 | `1701dfff0fe07c01694d6ed4e413391f61e09b1330b7381dfa88787595f38c0c` |
| [final-phone/375-dark-responsive-review.png](final-phone/375-dark-responsive-review.png) | 37264 | `476562c1f1c107de6f7360994bbacd6520fc642b79de8aadaa6c20cfd5fa4823` |
| [final-phone/375-light-responsive-layout-expanded.png](final-phone/375-light-responsive-layout-expanded.png) | 51457 | `b4ee7d95c8eb37b87218974179811946500bc5a6c9245cb93aaeb2208f773693` |
| [final-phone/375-light-responsive-layout.png](final-phone/375-light-responsive-layout.png) | 51412 | `f4ab79015bd7ec8ccc2dda273d0ad083bd4022e0735847308b92c80a44726b51` |
| [final-phone/375-light-responsive-reset.png](final-phone/375-light-responsive-reset.png) | 54228 | `531c549249ccf76a583d6c93d94082a68bc7977ed28e1b0c1f4c715c89977f90` |
| [final-phone/375-light-responsive-review.png](final-phone/375-light-responsive-review.png) | 36048 | `60839c660a116cbc40801d57b1b8ac24caf2edff6bb6399cef2fc4c521aa4e47` |
| [final-phone/responsive-results.json](final-phone/responsive-results.json) | 4624 | `14de546602053edef47f530e6bf275aa5c0fbd13392816cb06b986177e40b8a4` |
| [final-phone-recheck/375-dark-responsive-layout-expanded.png](final-phone-recheck/375-dark-responsive-layout-expanded.png) | 44168 | `21d6b3d1b8d9a06ba96d1b465a61203ce103e9e4998346ad2ddb0e65435f4aa8` |
| [final-phone-recheck/375-dark-responsive-layout.png](final-phone-recheck/375-dark-responsive-layout.png) | 48782 | `bfc8f08d55db30941cc7e7e27bf2a5d17c9f1afa67eaff1769faad2788c8b3a4` |
| [final-phone-recheck/375-dark-responsive-reset.png](final-phone-recheck/375-dark-responsive-reset.png) | 54296 | `1701dfff0fe07c01694d6ed4e413391f61e09b1330b7381dfa88787595f38c0c` |
| [final-phone-recheck/375-dark-responsive-review.png](final-phone-recheck/375-dark-responsive-review.png) | 33896 | `1c48bc96bd904d44fc5e55fe3410f98d0078fb64ac26a4b1ee64a75c7613ba78` |
| [final-phone-recheck/375-light-responsive-layout-expanded.png](final-phone-recheck/375-light-responsive-layout-expanded.png) | 43730 | `39e818e08cf5fdd0bfc6f1a539f8e19395da9b77472cc27e9a6533231726ac7d` |
| [final-phone-recheck/375-light-responsive-layout.png](final-phone-recheck/375-light-responsive-layout.png) | 47541 | `d03d278468c8a13021f473d128212ab3333c6102a3c49e4bf754846e17ea881e` |
| [final-phone-recheck/375-light-responsive-reset.png](final-phone-recheck/375-light-responsive-reset.png) | 54228 | `531c549249ccf76a583d6c93d94082a68bc7977ed28e1b0c1f4c715c89977f90` |
| [final-phone-recheck/375-light-responsive-review.png](final-phone-recheck/375-light-responsive-review.png) | 34553 | `82fb709f928776929fd1f035c14431f50ec0a2fbab5c77a968968ce50c5bbe5e` |
| [final-phone-recheck/responsive-results.json](final-phone-recheck/responsive-results.json) | 4686 | `7fe908efd28c4df3559ac3b6cbaef93cb2e366c39a089bb3a41cc32feeed4781` |

## Complete changed-file inventory

- [eval/evidence/final-cleanup-recheck.json](final-cleanup-recheck.json)
- [eval/evidence/final-cleanup-reset.png](final-cleanup-reset.png)
- [eval/evidence/final-cleanup.json](final-cleanup.json)
- [eval/evidence/final-context.json](final-context.json)
- [eval/evidence/final-live/1280-dark-breaker.png](final-live/1280-dark-breaker.png)
- [eval/evidence/final-live/1280-dark-complete.png](final-live/1280-dark-complete.png)
- [eval/evidence/final-live/1280-dark-human-fix.png](final-live/1280-dark-human-fix.png)
- [eval/evidence/final-live/1280-dark-load.png](final-live/1280-dark-load.png)
- [eval/evidence/final-live/1280-dark-reset.png](final-live/1280-dark-reset.png)
- [eval/evidence/final-live/1280-dark-review.png](final-live/1280-dark-review.png)
- [eval/evidence/final-live/1280-dark-start-loop.png](final-live/1280-dark-start-loop.png)
- [eval/evidence/final-live/1280-light-breaker.png](final-live/1280-light-breaker.png)
- [eval/evidence/final-live/1280-light-complete.png](final-live/1280-light-complete.png)
- [eval/evidence/final-live/1280-light-human-fix.png](final-live/1280-light-human-fix.png)
- [eval/evidence/final-live/1280-light-load.png](final-live/1280-light-load.png)
- [eval/evidence/final-live/1280-light-reset.png](final-live/1280-light-reset.png)
- [eval/evidence/final-live/1280-light-review.png](final-live/1280-light-review.png)
- [eval/evidence/final-live/1280-light-start-loop.png](final-live/1280-light-start-loop.png)
- [eval/evidence/final-live/375-dark-breaker.png](final-live/375-dark-breaker.png)
- [eval/evidence/final-live/375-dark-complete.png](final-live/375-dark-complete.png)
- [eval/evidence/final-live/375-dark-human-fix.png](final-live/375-dark-human-fix.png)
- [eval/evidence/final-live/375-dark-load.png](final-live/375-dark-load.png)
- [eval/evidence/final-live/375-dark-reset.png](final-live/375-dark-reset.png)
- [eval/evidence/final-live/375-dark-review.png](final-live/375-dark-review.png)
- [eval/evidence/final-live/375-dark-start-loop.png](final-live/375-dark-start-loop.png)
- [eval/evidence/final-live/375-light-breaker.png](final-live/375-light-breaker.png)
- [eval/evidence/final-live/375-light-complete.png](final-live/375-light-complete.png)
- [eval/evidence/final-live/375-light-human-fix.png](final-live/375-light-human-fix.png)
- [eval/evidence/final-live/375-light-load.png](final-live/375-light-load.png)
- [eval/evidence/final-live/375-light-reset.png](final-live/375-light-reset.png)
- [eval/evidence/final-live/375-light-review.png](final-live/375-light-review.png)
- [eval/evidence/final-live/375-light-start-loop.png](final-live/375-light-start-loop.png)
- [eval/evidence/final-live/results.json](final-live/results.json)
- [eval/evidence/final-live-recheck/1280-dark-breaker.png](final-live-recheck/1280-dark-breaker.png)
- [eval/evidence/final-live-recheck/1280-dark-complete.png](final-live-recheck/1280-dark-complete.png)
- [eval/evidence/final-live-recheck/1280-dark-human-fix.png](final-live-recheck/1280-dark-human-fix.png)
- [eval/evidence/final-live-recheck/1280-dark-load.png](final-live-recheck/1280-dark-load.png)
- [eval/evidence/final-live-recheck/1280-dark-reset.png](final-live-recheck/1280-dark-reset.png)
- [eval/evidence/final-live-recheck/1280-dark-review.png](final-live-recheck/1280-dark-review.png)
- [eval/evidence/final-live-recheck/1280-dark-start-loop.png](final-live-recheck/1280-dark-start-loop.png)
- [eval/evidence/final-live-recheck/1280-light-breaker.png](final-live-recheck/1280-light-breaker.png)
- [eval/evidence/final-live-recheck/1280-light-complete.png](final-live-recheck/1280-light-complete.png)
- [eval/evidence/final-live-recheck/1280-light-human-fix.png](final-live-recheck/1280-light-human-fix.png)
- [eval/evidence/final-live-recheck/1280-light-load.png](final-live-recheck/1280-light-load.png)
- [eval/evidence/final-live-recheck/1280-light-reset.png](final-live-recheck/1280-light-reset.png)
- [eval/evidence/final-live-recheck/1280-light-review.png](final-live-recheck/1280-light-review.png)
- [eval/evidence/final-live-recheck/1280-light-start-loop.png](final-live-recheck/1280-light-start-loop.png)
- [eval/evidence/final-live-recheck/375-dark-breaker.png](final-live-recheck/375-dark-breaker.png)
- [eval/evidence/final-live-recheck/375-dark-complete.png](final-live-recheck/375-dark-complete.png)
- [eval/evidence/final-live-recheck/375-dark-human-fix.png](final-live-recheck/375-dark-human-fix.png)
- [eval/evidence/final-live-recheck/375-dark-load.png](final-live-recheck/375-dark-load.png)
- [eval/evidence/final-live-recheck/375-dark-reset.png](final-live-recheck/375-dark-reset.png)
- [eval/evidence/final-live-recheck/375-dark-review.png](final-live-recheck/375-dark-review.png)
- [eval/evidence/final-live-recheck/375-dark-start-loop.png](final-live-recheck/375-dark-start-loop.png)
- [eval/evidence/final-live-recheck/375-light-breaker.png](final-live-recheck/375-light-breaker.png)
- [eval/evidence/final-live-recheck/375-light-complete.png](final-live-recheck/375-light-complete.png)
- [eval/evidence/final-live-recheck/375-light-human-fix.png](final-live-recheck/375-light-human-fix.png)
- [eval/evidence/final-live-recheck/375-light-load.png](final-live-recheck/375-light-load.png)
- [eval/evidence/final-live-recheck/375-light-reset.png](final-live-recheck/375-light-reset.png)
- [eval/evidence/final-live-recheck/375-light-review.png](final-live-recheck/375-light-review.png)
- [eval/evidence/final-live-recheck/375-light-start-loop.png](final-live-recheck/375-light-start-loop.png)
- [eval/evidence/final-live-recheck/results.json](final-live-recheck/results.json)
- [eval/evidence/final-local/c3-DQA-09.png](final-local/c3-DQA-09.png)
- [eval/evidence/final-local/c3-DQA-10.png](final-local/c3-DQA-10.png)
- [eval/evidence/final-local/c3-DQA-11.png](final-local/c3-DQA-11.png)
- [eval/evidence/final-local/c3-DQA-12.png](final-local/c3-DQA-12.png)
- [eval/evidence/final-local/c3-results.json](final-local/c3-results.json)
- [eval/evidence/final-local/fallback-DQA-06.png](final-local/fallback-DQA-06.png)
- [eval/evidence/final-local/fallback-DQA-07.png](final-local/fallback-DQA-07.png)
- [eval/evidence/final-local/fallback-results.json](final-local/fallback-results.json)
- [eval/evidence/final-local/parity-samples.json](final-local/parity-samples.json)
- [eval/evidence/final-local/session.json](final-local/session.json)
- [eval/evidence/final-local/waking-DQA-13.png](final-local/waking-DQA-13.png)
- [eval/evidence/final-local/waking-results.json](final-local/waking-results.json)
- [eval/evidence/final-phone/375-dark-responsive-layout-expanded.png](final-phone/375-dark-responsive-layout-expanded.png)
- [eval/evidence/final-phone/375-dark-responsive-layout.png](final-phone/375-dark-responsive-layout.png)
- [eval/evidence/final-phone/375-dark-responsive-reset.png](final-phone/375-dark-responsive-reset.png)
- [eval/evidence/final-phone/375-dark-responsive-review.png](final-phone/375-dark-responsive-review.png)
- [eval/evidence/final-phone/375-light-responsive-layout-expanded.png](final-phone/375-light-responsive-layout-expanded.png)
- [eval/evidence/final-phone/375-light-responsive-layout.png](final-phone/375-light-responsive-layout.png)
- [eval/evidence/final-phone/375-light-responsive-reset.png](final-phone/375-light-responsive-reset.png)
- [eval/evidence/final-phone/375-light-responsive-review.png](final-phone/375-light-responsive-review.png)
- [eval/evidence/final-phone/responsive-results.json](final-phone/responsive-results.json)
- [eval/evidence/final-phone-recheck/375-dark-responsive-layout-expanded.png](final-phone-recheck/375-dark-responsive-layout-expanded.png)
- [eval/evidence/final-phone-recheck/375-dark-responsive-layout.png](final-phone-recheck/375-dark-responsive-layout.png)
- [eval/evidence/final-phone-recheck/375-dark-responsive-reset.png](final-phone-recheck/375-dark-responsive-reset.png)
- [eval/evidence/final-phone-recheck/375-dark-responsive-review.png](final-phone-recheck/375-dark-responsive-review.png)
- [eval/evidence/final-phone-recheck/375-light-responsive-layout-expanded.png](final-phone-recheck/375-light-responsive-layout-expanded.png)
- [eval/evidence/final-phone-recheck/375-light-responsive-layout.png](final-phone-recheck/375-light-responsive-layout.png)
- [eval/evidence/final-phone-recheck/375-light-responsive-reset.png](final-phone-recheck/375-light-responsive-reset.png)
- [eval/evidence/final-phone-recheck/375-light-responsive-review.png](final-phone-recheck/375-light-responsive-review.png)
- [eval/evidence/final-phone-recheck/responsive-results.json](final-phone-recheck/responsive-results.json)
- [eval/evidence/FINAL-RETEST.md](FINAL-RETEST.md)
- [eval/final_retest_live.cjs](../final_retest_live.cjs)
- [eval/final_retest_local.cjs](../final_retest_local.cjs)
- [eval/final_retest_responsive.cjs](../final_retest_responsive.cjs)
- [eval/final_retest_session.py](../final_retest_session.py)
- [eval/RELEASE-CHECK.md](../RELEASE-CHECK.md)


## AL-F4 follow-up — 9 December 2026

[Follow-up confirmation and API evidence](AL-F4-FOLLOWUP.json), SHA-256 (JSON LF normalized): `78c50a38ef38986db032d31c62c6c43b137dcd4fce29d79f7559d5c9a25c3ca2`. This evidence records the user-relayed Taseen confirmation and independently resolved fork commit, keeping runtime attestation distinct from Git commit existence. Earlier raw files, failed probes and their hashes are unchanged.

Follow-up changed files: `eval/RELEASE-CHECK.md`, `eval/evidence/AL-F4-FOLLOWUP.json`, and `eval/evidence/FINAL-RETEST.md`. The original 98-file inventory above remains historical; the new evidence adds one file to the branch diff. No new browser run or Cost & ROI result is claimed. See the appended release report for the current NO-GO gates, checks and handoff.


## Resumed deployment gate recheck — 9 December 2026

[Fresh public GitHub/frontend evidence](AL-F4-RESUME-DEC09.json), SHA-256 (JSON LF normalized): `42b431e9e42ea5b0aed1154b89481addc8d813ebade2e7c399a7afb00fa46528`. Read-only check at 2026-12-09T18:24:33.039013+06:00; #90 remains open/unmerged, successful Vercel record is Preview, production frontend SHA unverified. Cost & ROI stays PENDING / NOT RUN; complete sign-off remains NO-GO. Previous scoped GO and all 92 original artifact hashes plus prior follow-up hash are preserved.

Files changed in this resumed follow-up: `eval/RELEASE-CHECK.md`, `eval/evidence/AL-F4-RESUME-DEC09.json` (new), `eval/evidence/FINAL-RETEST.md`. Earlier 98/99-file inventories remain historical; the new JSON brings the branch diff to 100 files, all eval/. Pytest: 1788 passed, 11 skipped, 35 deselected in 149.70 s. Final guard and exact published-head CI are recorded in #91. No screenshots/helpers/product code or hosted demo state changed.


## Post-#90 Cost & ROI retest — 9 December 2026

24/24 hosted grouped checks PASS; isolated local edge browser test 1/1 PASS; heatmap unit tests 6/6 PASS. **Scoped GO for observed Cost & ROI behavior; complete sign-off NO-GO for unverified production frontend SHA.** #90 merge `119772a` and its Vercel success are independently recorded, while production revision remains unverified. Latest user instruction: report before merge; no merge in this pass. Original evidence is unchanged.

PNG hashes below use exact bytes; JSON/CJS hashes normalize CRLF to LF. The runner also records its exact capture-byte hash in results JSON.

| New artifact | SHA-256 |
|---|---|
| [cost_roi_retest.cjs](../cost_roi_retest.cjs) | `85bb0be006cae507b171ba4a47af353485633689fc5a8e73d79b1e929995ce05` |
| [evidence\AL-F4-PRODUCTION.json](AL-F4-PRODUCTION.json) | `c8cb53e6620cbd55eb3213dff7e4d0360bef9875a1edd9c8e701413a52898b79` |
| [evidence\al-f4-local-edge.json](al-f4-local-edge.json) | `48efdc6714440545b1f4c5551a5b701138a1f56d13ded119871844a6b99e09da` |
| [evidence\al-f4-live\1280-dark-by-agent.png](al-f4-live/1280-dark-by-agent.png) | `78ca9f52220faed9e8c9beec13f9d5f87b9b0f774b680ae6029cabe8b063a091` |
| [evidence\al-f4-live\1280-dark-heatmap.png](al-f4-live/1280-dark-heatmap.png) | `5851286d15258c257eeedb7850a3af1a8d6887e247c4065266a134a1fc288e04` |
| [evidence\al-f4-live\1280-dark-keyboard-value.png](al-f4-live/1280-dark-keyboard-value.png) | `9fa6398170b42aadb90198ffbf6eac84c7f6eb0b261609fc88e1e3c4f6d7be73` |
| [evidence\al-f4-live\1280-dark-overview.png](al-f4-live/1280-dark-overview.png) | `852165c041f676480858b6839fa51abca999d1c23504fdc01fa6643af451bc78` |
| [evidence\al-f4-live\1280-light-by-agent.png](al-f4-live/1280-light-by-agent.png) | `b6e3e76c2208b90dda9a02061b06d388200c1fb2c6233ab4a11cf56cb6bb1028` |
| [evidence\al-f4-live\1280-light-heatmap.png](al-f4-live/1280-light-heatmap.png) | `b82628339575cccc57ba7cfa22eff981ffe5fde5286f178dd3eae6ce6b70eebe` |
| [evidence\al-f4-live\1280-light-keyboard-value.png](al-f4-live/1280-light-keyboard-value.png) | `067c308f95c7271569968243c903c7778a51e790163e9e83a532c4ba4985ad10` |
| [evidence\al-f4-live\1280-light-overview.png](al-f4-live/1280-light-overview.png) | `4a5a6804e4da3f0fb1df1962049a1483a7d0faab04c5cf5bae7457809df87a60` |
| [evidence\al-f4-live\375-dark-by-agent.png](al-f4-live/375-dark-by-agent.png) | `62a5b9270793b8c5711509d44716798dea02592894289cea4e3358da5cfa6527` |
| [evidence\al-f4-live\375-dark-heatmap.png](al-f4-live/375-dark-heatmap.png) | `a936c7f778ce531a2b54df8902ceb23eb5baa1b601938f4b1a20fed3470cbd33` |
| [evidence\al-f4-live\375-dark-keyboard-value.png](al-f4-live/375-dark-keyboard-value.png) | `d1249b4a470fdcd3d375290d1e37b21df43b92daf4feed524a456733256bb09f` |
| [evidence\al-f4-live\375-dark-overview.png](al-f4-live/375-dark-overview.png) | `9d175069155f7cfc6a1551567f781d09c0d749fd4d36f78fd54d05eabf3c4d2e` |
| [evidence\al-f4-live\375-light-by-agent.png](al-f4-live/375-light-by-agent.png) | `17c72eb47939943c2cffcc7916d4b2837601a659dabb68ed6eefe948fe36b77b` |
| [evidence\al-f4-live\375-light-heatmap.png](al-f4-live/375-light-heatmap.png) | `3e5991015db82773330f29470be5ca3a3f6971c04e481a571d4629d9c5740327` |
| [evidence\al-f4-live\375-light-keyboard-value.png](al-f4-live/375-light-keyboard-value.png) | `5bf91c3c586567fccd4fa90f09a28bbef2bd86c05f4f5276c6720e84a4591b2f` |
| [evidence\al-f4-live\375-light-overview.png](al-f4-live/375-light-overview.png) | `2001df528bcbfbf417fdadad06a1b8b81dfb34ce07007aeeef160498b01caf87` |
| [evidence\al-f4-live\results.json](al-f4-live/results.json) | `faa16299c2ec97dcf28cb22c9a3ca082d1cb768d9ce54faf10b85f16251c3fb4` |

Changed in this pass: `eval/RELEASE-CHECK.md`, `eval/evidence/FINAL-RETEST.md`, and all 20 new artifacts listed above (one helper, two standalone JSON records, hosted results JSON and 16 PNGs). The PR diff against merged fork main contains 120 files, all eval/. Earlier 98/99/100-file inventories remain historical. Exact final-head folder guard and CI results are recorded in #91.
