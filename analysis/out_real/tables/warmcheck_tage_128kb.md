# Sensibilidade do TAGE de 128 KB ao dobrar o aquecimento de 50M para 100M instruções.

| Programa | MPKI 50M | MPKI 100M | Var. MPKI (%) | Var. IPC (%) | Situação |
| --- | --- | --- | --- | --- | --- |
| 605.mcf_s | 14.2229 | 14.3333 | 0.7767 | -4.4749 | ok |
| 627.cam4_s | 4.4042 | 4.9729 | 12.9123 | -1.3072 | ACIMA DO LIMITE |
| 648.exchange2_s | 1.6757 | 1.6577 | -1.0718 | -0.5269 | ACIMA DO LIMITE |
| 649.fotonik3d_s | 0.0008 | 0.0008 | 0.0000 | -0.0367 | ok |
