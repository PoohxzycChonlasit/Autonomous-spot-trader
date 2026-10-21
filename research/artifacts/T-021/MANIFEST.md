# T-021 H6-NR7BO evidence MANIFEST (สร้างโดย T-029, copy ไม่ใช่ move)

- params.json sha256 = `c7dea44bae4f1b1fd3e41983a08ac70e74acee0a289f4e7bd6ced354ced45653` → ตรงกับค่าที่คาด c7dea44b…5653: **True**

| file | source | sha256 copy | sha256 source | match | mtime source (ICT) |
|-|-|-|-|-|-|
| gate.py | `/workspace/h6-nr7bo/gate.py` | 21e26b0917f029af33b8f405acd14a86fba58b65249b6d64b802f9703af46692 | 21e26b0917f029af33b8f405acd14a86fba58b65249b6d64b802f9703af46692 | True | 2026-10-15 03:11:03 ICT |
| T-021_gate.json | `/workspace/h6-nr7bo/T-021_gate.json` | 4f80835c4a97996400732eccb10d18d735998438c681fdf8da44c6188e9fee1e | 4f80835c4a97996400732eccb10d18d735998438c681fdf8da44c6188e9fee1e | True | 2026-10-15 03:11:04 ICT |
| params_v0_pre.json | `/workspace/h6-nr7bo/params_v0_pre.json` | 7fafd87a02ed1285a39f5f4f9c18e020da7eb74901a3e3e0520a93ae153326d1 | 7fafd87a02ed1285a39f5f4f9c18e020da7eb74901a3e3e0520a93ae153326d1 | True | 2026-10-15 03:12:38 ICT |
| params.json | `/workspace/h6-nr7bo/params.json` | c7dea44bae4f1b1fd3e41983a08ac70e74acee0a289f4e7bd6ced354ced45653 | c7dea44bae4f1b1fd3e41983a08ac70e74acee0a289f4e7bd6ced354ced45653 | True | 2026-10-15 03:13:38 ICT |
| params_diff.txt | `/workspace/h6-nr7bo/params_diff.txt` | f874afb9330f76b96cf2b86a6df410d0781b11f973ab870772893921d1d91233 | f874afb9330f76b96cf2b86a6df410d0781b11f973ab870772893921d1d91233 | True | 2026-10-15 03:13:38 ICT |
| run_oos.py | `/workspace/h6-nr7bo/run_oos.py` | 1c800eb0f1e773258ad53f94ca9708fb1810ea0f5e3c207a4e041daa09bede1f | 1c800eb0f1e773258ad53f94ca9708fb1810ea0f5e3c207a4e041daa09bede1f | True | 2026-10-15 03:14:00 ICT |
| results.json | `/workspace/h6-nr7bo/results.json` | 8b94809471d45315b7388a4b0e04e74d9995c25d76c1f171e7fd505eaa133bde | 8b94809471d45315b7388a4b0e04e74d9995c25d76c1f171e7fd505eaa133bde | True | 2026-10-15 03:17:29 ICT |
| report.md | `/workspace/h6-nr7bo/report.md` | 8760c55c74176c87e52f344c497db19cdbf91899fce13630e00af9328865c636 | 8760c55c74176c87e52f344c497db19cdbf91899fce13630e00af9328865c636 | True | 2026-10-15 03:17:34 ICT |
| variants_tried.json | `/workspace/h6-nr7bo/variants_tried.json` | 54ea718a208229c74067c596fe47aceb40e64242edcc4ffde5bb0c99db5019f1 | 54ea718a208229c74067c596fe47aceb40e64242edcc4ffde5bb0c99db5019f1 | True | 2026-10-15 03:13:38 ICT |
| dl_oos.sh | `/workspace/h6-nr7bo/dl_oos.sh` | 15f7ba37c5db4edcf6f5fd8270ae8f706600e583d57d24ad9004eaba3435e517 | 15f7ba37c5db4edcf6f5fd8270ae8f706600e583d57d24ad9004eaba3435e517 | True | 2026-10-15 03:13:38 ICT |

## Verdicts (state.db, read-only, quote ตรงตัว)
- row 29: T-H6 | VALIDATOR | REJECT | "test #6; BTC CI[-0.81,-0.14] ETH CI[-1.38,-0.27]; gross negative; integrity clean" | 2026-10-15T03:18:41+07:00
- row 30: T-H6 | RISK | DENY_PAPER | "combined OOS maxDD $15.03 hit $15 halt; net negative" | 2026-10-15T03:18:41+07:00

Risk evidence (`/workspace/h6-nr7bo/results.json` → OOS.COMBINED.risk_base): max_drawdown_usd=15.03 (> $15 halt, halt flag=True); max_loss_per_trade_usd=0.78 (worst trade −$0.78); n_trades_loss_gt_1usd=0 → sizing ทำงานถูกต้อง

## data/ listing (184 ไฟล์, hash เท่านั้น ไม่ได้เปิดอ่านเนื้อหา, ไม่ได้ copy)

| file | sha256 | note |
|-|-|-|
| BTCUSDT-15m-2022-12.zip | e61c7c885847e5e45a4cff8800dc275bb570d3591ed66046bed2ff0b051fe8c2 | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-01.zip | 1d03d63df33a4cdb234397054593666f6f6b31aa4d2e3d823bd4b65877fd377c | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-02.zip | 400a9759346d20189f6fd20a688dc75568f78c5a3da73f4bed0a54a0c8341b15 | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-03.zip | c9871c6908687def566067cbadd1e0bab4740956f4d842992b7da52828ccae96 | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-04.zip | e21f8e8b6caeca003f40668496b08681856c5b0cba19f7865523426ecbbd72c6 | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-05.zip | 654743cddb8c3930543fd45661755aced8ec8052b33ebc6e791c44623255f30b | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-06.zip | b4a0d0d98910e37e14922ac4cbdca3f759bf511adb7ef5f067c18b154ad7da0f | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-07.zip | b7291ae9886e9d6087f3630ca6fb561eadec5162576c7979521ebedbae701dd4 | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-08.zip | e0394875cd40e4aa5a7fb52f157b22a9a9afae1e9b7477eedb1e9d8ab936f6fa | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-09.zip | bc7164f859cedeabd940fd262616a20eb991703f1f92c3883b6ee662d9127dc1 | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-10.zip | fea186b52b2c9a4044cf6ab9cb82be5c68e70abfa39a2eb3197e084e0c331ad5 | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-11.zip | e9c55ca59b275a4527ccea513904dfc6579c907683de4bfc33346044ee37933c | hashed only, not opened/parsed |
| BTCUSDT-15m-2023-12.zip | 7101778274e14957e6af9fe4c2030e7b70a20b4f3f08b8eafbafba8a3dfbe2e9 | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-01.zip | 20c617e34b350f61d4bba493154ddec76b9f2ecd449a94410a60ba75efd488ce | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-02.zip | 55066890cd3a76c97c05e94213311b17a4146d697f6abe8762b3edae8495b20e | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-03.zip | d42824b930c63b31c0217e39d9ef22671a79b695330a63dda68df8ef04dc81c1 | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-04.zip | c9d04ed29b5103131db2f9b7c7dfe1d42f10cc889a01e9cbf0dd23b00f701cab | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-05.zip | b093a42ba168fbdb34365067a3e0fa714a8856840a9abd12188378b6e54eddb2 | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-06.zip | 41e0e7ecf5087b343daa183d2cf9a0f5e33e1f279a1d529e39845223999be0f1 | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-07.zip | cd60b795c1cf5b33e6899b474152a89e0f07953a6dabb9514a3269274ad390d4 | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-08.zip | 44e084e916a4c661b2177741d71438916388c0d34554f63cb147973aac13b094 | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-09.zip | 2135a835c5b7be91f6015d182b393b115a40aea8a83193a096f23d2c8447b9c0 | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-10.zip | 2e5b200be53e7196f1c73b06f3fb33caee04d2efd191b08d45049dd2a287d326 | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-11.zip | 4589ca348cb6547a59dab9cafd3ca474631f3817bfe13e692607f1074cbe2818 | hashed only, not opened/parsed |
| BTCUSDT-15m-2024-12.zip | f7df52b68d68c03936b886f6fa056027959e307310d27c05175fd74382e5ec9d | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-01.zip | e2070d7dfd1ad7ade38589fdaa44366f9bd686fa750259a56b39111f7f49ae73 | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-02.zip | 75b92f4005f40dc8f9bb6ac2f48edef0e1fbd3d9603709b25355d11a76bde949 | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-03.zip | ae17d51ad99cc5b7498d9fdb591af40601d001af2f08a0e08c0ac1a514d11445 | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-04.zip | 4c5e24448a99a67756d6c692239a97b9ca7607088f0822ac2a38064afe31cd8e | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-05.zip | 3f281b71006c4675852627577e243106492976f1ed8bf63cb477d6c2c587b73c | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-06.zip | 38e4a053cd454454fbd59071a7d83e1c2300cbf33244b2c7b1c8e43b0001e70c | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-07.zip | fde0f69099200a5c7a9e2df29c4a30192887dee417cc27b75b78ac156b82ce7e | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-08.zip | be96bc6cc5a7ee230e6991641d997784c9c5fa8a416ef63d09cc39c722debb02 | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-09.zip | b8c6bddf326809830bc5e21043222850699890ea0947d13d1fb98e13339191ca | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-10.zip | e70fe6171cc61d01a915c7c7c22f325723c1d7d5216223472ed487f72d693524 | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-11.zip | 23040caa8960c13e0a4875504bb6042396b9fee5eef2ea08e12c5249f51d61df | hashed only, not opened/parsed |
| BTCUSDT-15m-2025-12.zip | a263be5b80c459621d1cd20018951289c64e08891b8425a1dd78c0ee1f490cea | hashed only, not opened/parsed |
| BTCUSDT-15m-2026-01.zip | 545a4a8f7ed9aefb9f4d785778f76ae4ce2679c2929a62c10899fee96dec82fc | hashed only, not opened/parsed |
| BTCUSDT-15m-2026-02.zip | d09bac6fc336d31e943427071bcbf448f024d3116255edbbe5c9646993f700fe | hashed only, not opened/parsed |
| BTCUSDT-15m-2026-03.zip | 1ecf7fcaffea810ee26e66eac1e3aa2f1fdf4d71330ea2cb2c5e6c0195c964a5 | hashed only, not opened/parsed |
| BTCUSDT-15m-2026-04.zip | ba9adf37ba8dc020618db953888cb9a6e1ccc4f1ae62c026b2d99ed66e92b853 | hashed only, not opened/parsed |
| BTCUSDT-15m-2026-05.zip | 1df53032797db1ca7ab680d9aa726b6cd591e0b7ae0e13d6b5e1bbfd1bd04b8c | hashed only, not opened/parsed |
| BTCUSDT-15m-2026-06.zip | 1380a9c33e1025bdd4bbe690fd1bb67e37ca8b57d50dfc2993ba36d9dc4a1c7d | hashed only, not opened/parsed |
| BTCUSDT-15m-2026-07.zip | b043676622c6abcf82eaa07d9c149028aead438636fba1ef97cd88bb6ce1bab4 | hashed only, not opened/parsed |
| BTCUSDT-15m-2026-08.zip | c46dee1dac1460f9b0067175e282c98fd2b2e7506ae4d35f0a644d3c07b174fb | hashed only, not opened/parsed |
| BTCUSDT-15m-2026-09.zip | 0d452e884c1bdd20bbb414b8feab30753e8e9ebef3e8c821d8a54eef48859cd0 | hashed only, not opened/parsed |
| BTCUSDT-1h-2022-12.zip | 69c5e5f01df947bfea48ab3c8e2f462b7358effa9e2700489a4ad0dbd29b24aa | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-01.zip | ea8caf7fd56c7f7143723f56f8d12a2fc0b643badbcdae5c660db2d11454a11d | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-02.zip | 53525b700548a19488fcb8754778acdf7941c9ba0b6e7eb548a51a376ef8d86b | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-03.zip | 7f2afb8e0179a57ac31eab5205660298ba5eb77039ac2e21aef9b715ff3d06ce | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-04.zip | 1787dc83836deafaa77d4276cbe3b3ca1fe0083b3017079e3560605ff4f7a4ba | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-05.zip | 16b33557a4a4040fc56c711f4b1a750ebafb5a7f8dd46c060d9fc8c66cdc1982 | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-06.zip | 05f87fb5f004ee0aff019adb7015afab8df0baaaf2b77154d75ae53e18d59b11 | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-07.zip | f49a738a793055a583784e78a54840a43861fd110118cbe1add14ef1afb63032 | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-08.zip | e983243d44536a06ff4707cf35df29f636fe788e6fb69c3b3feed2ef43d343d4 | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-09.zip | 28e12ccaf15745bfe11f570b9079793750047fde3d340fe0231858b26bc0f9d9 | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-10.zip | 165ec50601f914d6c41b776414096bc73974bf45fcd41aaddfedd1cf66cb6c6e | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-11.zip | 4f550d182d529839dd9cfc28ef0ecca8cd8003e991067e92a2af5b9e92762f49 | hashed only, not opened/parsed |
| BTCUSDT-1h-2023-12.zip | 6117d93e3eb6574df6b0087a45cf12e171afe91789b523b0bfcce00d8f1b6e37 | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-01.zip | cf873a185bd5b24b8e00034e49583fcb49928e0c3a45c6fc27a632a683655417 | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-02.zip | b83aa7319ef1d4baa7b923c0fe802b88dfaf241c7456af295f1f656a24379b33 | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-03.zip | b0851daf609d6ab82fdf8f1d1c4fbd974bc1b4e6530a832067516ac1c2be63a6 | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-04.zip | e266707ad2ea3cd4680bf1ac5025f0c1bfeb38e703374a91f8dc193d1ec8d48f | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-05.zip | 077c71eec71a8ecf2edb6e3a3927b600b8f358fd37066ce120c19fb5302a9ab8 | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-06.zip | 2e1f968fa34b9feabfb19cc6eec47a146e20d64a706f4b17d0babf4d2f475c39 | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-07.zip | 41fd58a70ae40bebb74682555cc5054709f8dde0f5c8193ae2103dac95274e5f | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-08.zip | 88521a975ee7bfdd21f891d81f4243a01b90b977cf525d11747e27c66e3bad60 | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-09.zip | 123f402c6dbf19b9b72b4af7ad4d5325c73ba4833148cc398b803d7a34ac5c5f | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-10.zip | 393b18ad2634f0cd3b2fd54321c8286ea143419cf3129b4cc44e089681912b03 | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-11.zip | 7a51fe8811c754ff43a2be0ba10e53a6d4218521e27ac765fbc9a1ca0fc15bac | hashed only, not opened/parsed |
| BTCUSDT-1h-2024-12.zip | dfec812f73a84257b195cbdaed34d020fa77e845625c061c13bd6a60e7ef9372 | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-01.zip | e7f2aaa5396a8062a57ab29ce9fab2d76b2c84ec58815d4ab7b3fe16f78c7118 | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-02.zip | 7420f55c93f61d7e734fc9d2507c7f2fcb5eaf48112277cecd241d4e1dbf3bd5 | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-03.zip | b5ae8bb57e5e526c2050c9f8229b723871a5af47d80c53453abf61847a5f3aa6 | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-04.zip | bbec48ed5f7b603bbceff943ad0dccd3c29cae6d14161bcd2eabc9f762ff0a35 | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-05.zip | da6213bf4c57ea60faed3ef1f6a0ecb87f22ca7a3a67614604cf44d2d6b265fe | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-06.zip | d0760943538f48032dd066401e53f46bbf4868e6545929678e23bcdee032a5e8 | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-07.zip | 487738ee596380eaad32a2a93c75d17e1ebdd165a9b544c0e44be36079f5c02e | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-08.zip | a99ec5bac64333fb521b2ab1bac5e8387eede6413cc7841656a02be95613c64f | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-09.zip | b0ad5b54097f6adb440d07204fd215dae9b224fb73569fd4309a55c9234d46b3 | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-10.zip | 5426b1b48905963d50e11d1243910b5fa05a89c9a2003bcd5082561d352a2123 | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-11.zip | 1f28f02e33e1f19e5163cd45b67c07b3b75870e78dbbf9f861d1348ca372d942 | hashed only, not opened/parsed |
| BTCUSDT-1h-2025-12.zip | d546c6e44b443e34cef5122043c5cdd3b9c76980e23cc408dafd9f6f76d65c05 | hashed only, not opened/parsed |
| BTCUSDT-1h-2026-01.zip | a40e86beb4f1e6d4b19ca022c87b8b2f0e4e40874d349a5a75b27baa9634c858 | hashed only, not opened/parsed |
| BTCUSDT-1h-2026-02.zip | 0be4e5c92892495c5da5b371fe8755f2d508b28a58414b4171284480806ed6c4 | hashed only, not opened/parsed |
| BTCUSDT-1h-2026-03.zip | 44f383f9423f96cdc29e03b4ba8062296763dd740ab1d93f04b62c88bac30aa6 | hashed only, not opened/parsed |
| BTCUSDT-1h-2026-04.zip | 9f8e49b70978177414a005a6e84b1cf891f97b0196526cbd579535449c14b6f6 | hashed only, not opened/parsed |
| BTCUSDT-1h-2026-05.zip | 11b8537dc1769a7de9d6cb2e0354dd4a376018986a826c67d1078e25fbf8fb80 | hashed only, not opened/parsed |
| BTCUSDT-1h-2026-06.zip | 7c446aee297f382ee92b8d9b3300a1d7c21bed8166118f3bb261275bed5e308e | hashed only, not opened/parsed |
| BTCUSDT-1h-2026-07.zip | ec98553c10acdbf3f210c55045614e8d3daf616e407c36718269361b1e972b16 | hashed only, not opened/parsed |
| BTCUSDT-1h-2026-08.zip | 1fa85817e358f73e0dd9509f6f31c79bf9b23d9470971a882c8f814871a3fccf | hashed only, not opened/parsed |
| BTCUSDT-1h-2026-09.zip | 39b31046d702bd7e482e03b125d6fbfd730147aa5d9ad03d8b04bf1961a8e9bd | hashed only, not opened/parsed |
| ETHUSDT-15m-2022-12.zip | a3db71ca486fc15f4cc70e1f6d3d16ded7dffb6357ed7ea0710335a38ad8a039 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-01.zip | 1575719192e93650a4f1aea522ed4c7beb909cf7ca46beb047918aa838897d34 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-02.zip | a76ad91c947eebdadfcc89ff7cf210204f3e4609c0716dad992db7e83ea4ad43 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-03.zip | 63f591e35691c501c232b06a980641f87aded1f9497281ad279999babaca1e71 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-04.zip | c4931decfaf9c153071727bfeb004c7689aeae1f7e0704b82a04edbf2834f1d1 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-05.zip | 52258dbce42595e70fe2073a9f8324fca6a6da5fe4b5223e1540b82442837849 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-06.zip | d6b6868b735a099f099a77fe51ef5cd8eb86d83aaf85c86d5c8e745e90d4dbaf | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-07.zip | b874cf5e8e2396dd8d13bab1340bc528574a658ad339b249f3f0dc95050dffd1 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-08.zip | ba3c20e3309010d3d175cc76d13eb1acc71f6d32b483da5b48152b623e17ac38 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-09.zip | 79639262ec81de75316658777b3caf4ecbaf477c2968f56941a0a738c7d26969 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-10.zip | 6445662660f6f715b510ff8e1caf8d775cf5b72fd7b96f70082adfac1336cddf | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-11.zip | b1feac3245419158f0017a82f95f2199e2172373638f0751ace1c8323ed99f43 | hashed only, not opened/parsed |
| ETHUSDT-15m-2023-12.zip | 8d74c7e0013b6e5e5dd372073de9bd80d11ce271be2addf9a6b06561705e239e | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-01.zip | a52f64be0752ffd8f1abeed7446045ff2d3c39855e77b636c30ccf2c06ddd008 | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-02.zip | 1e02fac59990c6eeec1f37f5e7fffb0e34279834a78c5934896c098380c59d2a | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-03.zip | 0c403af70b056779054d16b81fbd904864738c8026b40622da5ae28632a8f945 | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-04.zip | b2601ce5ceb71d46d3889beaacad971d823393a7dae78e68852e52da758a0c78 | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-05.zip | 606e908fe6de46f3bc2e950434093be686fefaf24946d59a897ddc7a48c2b1f3 | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-06.zip | 7a79f1af25487217a1b187163a98e2df10c27b4ea2050bddf0199138feae3613 | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-07.zip | 9158fc53f283c3c467a411fb4a12d235fe53225904b6c75ac4bcb237cdea364c | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-08.zip | d69a001670428e83a8dea90d5fb7bacbcd777410e98293318674e0aa90a5daac | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-09.zip | 4ae6d427ed21138f96f8ea47257812640da2000ea72e608f86701c4983f68700 | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-10.zip | ebb1d763fabab7d32025015e0229fccedaf3d768165d03a5df2756995fb75d32 | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-11.zip | fc64a5f1201c6b59f9a3e476e17de2eecf5c2d71141be86bc50cfd10fb43f37f | hashed only, not opened/parsed |
| ETHUSDT-15m-2024-12.zip | 740ceb801c523850370500e757062a0f1fe4070f5750ef173799c6427fe4a4fd | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-01.zip | 84bad649817269f4e97b6c567c5dd177a4e1d21921ce216798406bf5e2dc39bd | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-02.zip | 34f7721028e6a920fdfab4ba101f2ae36ad059928d2f778f062742f8281f7781 | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-03.zip | d92f5ce9a31ba3110bedff7af9cd6e0708ebe1e02e139157ff29bdc22f01fc33 | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-04.zip | 106eefead6ee2254283f6b6bc6e1e6d38d7f59bb386131323fefe97dcfffae34 | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-05.zip | cc6d10fe84ceafc6bc5a9d7364ec14d18408ddb7e19113a51dc987315566925b | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-06.zip | 7b9b239a5a4954f9dbdc4e06e596075de0a3af6794952c5b1719d7efb3f60b09 | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-07.zip | 53df300524898205f202fc57338be2fea06fd4da2b1cc176c4de6952751176c5 | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-08.zip | f44311feba03aa7b9a81327060a58b60d738f932e73067a5f43caac804829054 | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-09.zip | d9246e0929570bcbae6fce12734c025bf407af3559a02cc99418aca04b02135d | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-10.zip | ddb2b2851af41e31794d00d663571523a1709b631fd7444933824cb9ad5edd85 | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-11.zip | 288889103766ff11ec404e74a92c1e1ceb0884e40d9f653922207dd566f35d20 | hashed only, not opened/parsed |
| ETHUSDT-15m-2025-12.zip | b4270c918a02f78800b6390e94af525f29c8554d27cc13cf6b62537691476df8 | hashed only, not opened/parsed |
| ETHUSDT-15m-2026-01.zip | f9b69306bb83aabdba848b7b0e39eae08ef06bce33a8e2df43e4e4d9319c28de | hashed only, not opened/parsed |
| ETHUSDT-15m-2026-02.zip | 88c42f0ae1ce10df10784d00b692d59114ea3739464d2d0f1ce5a3a6726d5bf4 | hashed only, not opened/parsed |
| ETHUSDT-15m-2026-03.zip | 4db1d336066d4e3a89d53f4e2c8de009ee91944de20b4096d01cee73e04f5cf2 | hashed only, not opened/parsed |
| ETHUSDT-15m-2026-04.zip | c86b7752f8eb21a15a20b7197d0951a5ddb523628a6756daeece3dcb96ca2f7c | hashed only, not opened/parsed |
| ETHUSDT-15m-2026-05.zip | 487c08d03a03d1ff7adac5d2d61b009165bd364e4ec44a0c5ca0dda44ef780b5 | hashed only, not opened/parsed |
| ETHUSDT-15m-2026-06.zip | be1199a81d8064fe6193f2993de58f75f4a57fd9ca11a5e8c7c7ba2ca50fa9ce | hashed only, not opened/parsed |
| ETHUSDT-15m-2026-07.zip | d4742ef1a072a4662f371ddd56b4388fb2af68310c70831ccfadda89bd29b8c8 | hashed only, not opened/parsed |
| ETHUSDT-15m-2026-08.zip | 9fee5627c59a8eba386ea8574db136dced264ffb0c41e69975008a25d6e18ebb | hashed only, not opened/parsed |
| ETHUSDT-15m-2026-09.zip | 88bb25ae0989bc335a1a1eb0e661a32b3984369ff94b6e8db888a82e916b4b1f | hashed only, not opened/parsed |
| ETHUSDT-1h-2022-12.zip | 6f704c3ed1be5ce404b5ca53e733e42b005308714218ff9e21d15e7cfb128f01 | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-01.zip | 6a646f674ecfa736db1e6fd0c4ebaf26594806efde851f2c7081aec533714e3d | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-02.zip | c23f2ce377caba0279a932cfea93701bd02c996879293c5c395eaba06a943039 | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-03.zip | 90d268be1e0d39f7411f88ca3c0f21fe110fee7ff3c1dd054555e1fea6e22d8d | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-04.zip | 36598c7b9ac93706b8c9f9e6da11bc2137f605c442dab139ac35e397efcd9473 | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-05.zip | e03f762cd90b9a4eb6bf3499a05f4df84a71fd23f18d8b1b9c2e88eb469b0f2e | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-06.zip | 7ca4b8f6f6ff04f6899fe49b68df2c7b60841dfadb4a334631491af2d192bfbf | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-07.zip | b141e7b3ec07f24756b1c5c27b562acfe06d331678a49c493a5fa2cba44eb97a | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-08.zip | 25930d0ba8280ec82b879d130071582c3ee4d5a1fbe31dc34c016b2c314d3525 | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-09.zip | 3453dc6570a7193ab358e5a4c592439b4073028b1ab09412610d9409cf330219 | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-10.zip | d91229dd47c4cf53b8e326b500295a4fb9f0316faca0e2149076065bc53ae049 | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-11.zip | 2be46057e4a5b40b4b7c6bdf5b163aa22e353048e62907e730cd471fbf3a62b5 | hashed only, not opened/parsed |
| ETHUSDT-1h-2023-12.zip | 89ec0d0b4f4ee72f4f1c2fad52ec1d94435d525bb107ae23d6f9716c77dbc428 | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-01.zip | 1fdb3a8fa6b77ef30ef17ed4b71b184172ef1f812d83bd0f50bbd08e71a92057 | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-02.zip | f080ff288b2f7e85e78c5370a8a3258b93f85531ff96b4131c1b7889649a8ba4 | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-03.zip | 4eb16ab0c5db15e5e0d77827f5c19c215c7ce601a5501d9563b75bda7602f46e | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-04.zip | 8b710fad720ae0bc75eaded37b3add95ca49122ae398f3f6e33e57e864da781e | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-05.zip | 0307d64f0d9ae6ff4001442a014d7b02dcbc5a003dcc36ba139f1c9695996b51 | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-06.zip | 59ee6920bd72d93d1130c89711c93ea192bbfd5f82b548dcb0448f66450f6a06 | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-07.zip | 83181cfcc1f1e32a542e2c220cbd58acd1c550cc64ad1e2c414e47088266aa7c | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-08.zip | d908255a48978f6acb769c4b856a3307c58a8c19dbf2b3b7f10067245d5e8b89 | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-09.zip | bfbdda97d03abac469199120ec3c2f1305e2d5947e9155ff84dbeafe33cd4a67 | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-10.zip | cbb13664485b6c9a6365da7ae23299b722ab5926a6aed516add486ef501883bc | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-11.zip | 29cd30419b86d5dff5467a7a81d43e492aaaeb3669db216ab8badaad5fe610ec | hashed only, not opened/parsed |
| ETHUSDT-1h-2024-12.zip | 84312b7dc2b5c903853c78d94f587ef1d24b7960d7bd95f5bfe3afc3db006203 | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-01.zip | f7350a6f3b51de466a0db52ba890cf296d4faeb6e84811b9606f87ad39ccf3ec | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-02.zip | 40c2f73850422d47ca7d044959cecc39ff3416f6e3c88f30636da4a01a0b6e31 | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-03.zip | dc32ecad498d19f8663633196ec84cbd480595c89aa1ae6062c0fa0b8d9bd11d | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-04.zip | 73f39799fae1ba4ef291c6785b934a6c817426ef8ef60e1bdf42078efd27893d | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-05.zip | 720a319face496acff79d8e6279b9b03f31495097d555c74daa076cd66421bee | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-06.zip | 780788805b48a094886590d939ef45372db2ee053aa5d464f8e135121df2b8eb | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-07.zip | d5c4c2482004a49b479ff5bfbdb885b25035ace24e5f95edd8057507718df366 | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-08.zip | 1ebdd24f8e1df5369518b721fdb0bfaaca9892ae71499b82783194573f804cad | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-09.zip | f83ffff284b408574a4571e83fabc5c641e20edc71818912541cc38ec7e1be43 | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-10.zip | f3668059619d772ae8f7167d82666dcc6e2f88f17e6fd66a4a8098c9cd8ba042 | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-11.zip | 3c0171cdd5eef1ece36c818ace3a07cc48e331cb9d991488a8db917bc496b78d | hashed only, not opened/parsed |
| ETHUSDT-1h-2025-12.zip | 7a7a35ce7b9be9bafa0a00c47370acc57a48329a3289c21cb19f1185f6430fdb | hashed only, not opened/parsed |
| ETHUSDT-1h-2026-01.zip | eb060da7fb1adc65c7999f7d1f4f3b004edf2335311bb32d05a86f9577c21106 | hashed only, not opened/parsed |
| ETHUSDT-1h-2026-02.zip | 8c8c6e664688497711832add90349b8617caf7e8892f085e97fe4290989fe78b | hashed only, not opened/parsed |
| ETHUSDT-1h-2026-03.zip | 0bf4dc37f2b201a8891f63dd76164742ed7d4fa24c24065a2e7709f34488ff74 | hashed only, not opened/parsed |
| ETHUSDT-1h-2026-04.zip | 46d62ed100717d8195bce4c07a41dc7606f41abc491ca71f9bfe653d2b92bfc0 | hashed only, not opened/parsed |
| ETHUSDT-1h-2026-05.zip | 8c4cef22ad7046183621f1a41155e91301780a3c9f377d7770763027b08e2462 | hashed only, not opened/parsed |
| ETHUSDT-1h-2026-06.zip | e24954ab4ada9dc5f6bbf9ac30275d459a5729fb522f045f627296b4ad7ee985 | hashed only, not opened/parsed |
| ETHUSDT-1h-2026-07.zip | 5e8c974c008689943b473ccc5890707d0c2cd0b7e71bdb28c0ad65a87abde338 | hashed only, not opened/parsed |
| ETHUSDT-1h-2026-08.zip | ebac99df5b1d9c84c56ea8f7a86daf09bcb43f8fdbded0049fec5205ab977dcc | hashed only, not opened/parsed |
| ETHUSDT-1h-2026-09.zip | 04a3deb832f99c5f4e961c28baa4c6856b1f1cc5a7d887068aafeed6a717f4ac | hashed only, not opened/parsed |
