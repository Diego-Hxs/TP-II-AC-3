# Sensibilidade do TAGE de 128 KB ao dobrar o aquecimento de 50M para 100M instruções.

| Programa | MPKI 50M | MPKI 100M | Var. MPKI (%) | Var. IPC (%) | Situação |
| --- | --- | --- | --- | --- | --- |
| 605.mcf_s | 5.6240 | 5.6606 | 0.6499 | -0.0780 | ok |
| 627.cam4_s | 6.6133 | 7.2416 | 9.4999 | -1.1400 | ACIMA DO LIMITE |
| 648.exchange2_s | 4.6262 | 4.5638 | -1.3499 | 0.1620 | ACIMA DO LIMITE |
| 649.fotonik3d_s | 0.9372 | 0.9376 | 0.0502 | -0.0060 | ok |
