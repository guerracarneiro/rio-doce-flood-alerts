# MAX curta por cotas críticas (> 4,0 / 4,5 / 5,0 m): classificação, episódios e antecipação

**Natureza:** `DESCRITIVO_SEM_INFERENCIA`.

- **Origem das cotas:** definidas pelo pesquisador para esta análise, como cotas críticas de cheia.
- **Fora da família inferencial da F7:** ficam fora, e não são pré-registradas na D080 nem otimizadas.
- **Regra de evento:** M(D0,h) > cota, com operador estrito (igualdade = não evento). Igualdades exatas no limiar (somadas em todos os modelos, cotas e h): observado 0, previsto 0.

## 1. Episódios observados

- **Definição:** corridas de nível diário acima da cota. Uma separação de 7 dias ou mais sem excedência separa episódios.
- **Atribuição:** ao ano hidrológico do início.

| Cota (m) | Episódios 1997–2022 | Anos hidrológicos com episódio | Episódios com início 2023–2026 |
|---|---|---|---|
| 4,0 | 79 | 27 | 10 |
| 4,5 | 60 | 24 | 4 |
| 5,0 | 50 | 23 | 2 |

**Catálogo do período de teste (privado):**

| ID | Papel | Início | Fim | Duração (d) | Pico (m) | Ano hidrológico |
|---|---|---|---|---|---|---|
| L4.0-080 | EM_CURSO_EM_2023_01_01 | 2022-12-23 | 2023-02-01 | 41 | 7,23 | 2023 |
| L4.0-081 | TESTE | 2023-02-11 | 2023-02-12 | 2 | 4,34 | 2023 |
| L4.0-082 | TESTE | 2024-01-07 | 2024-01-08 | 2 | 4,43 | 2024 |
| L4.0-083 | TESTE | 2024-01-26 | 2024-01-28 | 3 | 4,35 | 2024 |
| L4.0-084 | TESTE | 2024-02-24 | 2024-02-26 | 3 | 4,48 | 2024 |
| L4.0-085 | TESTE | 2024-12-26 | 2025-01-17 | 23 | 4,96 | 2025 |
| L4.0-086 | TESTE | 2026-01-25 | 2026-01-27 | 3 | 4,76 | 2026 |
| L4.0-087 | TESTE | 2026-02-12 | 2026-02-12 | 1 | 4,09 | 2026 |
| L4.0-088 | TESTE | 2026-02-27 | 2026-03-03 | 5 | 4,21 | 2026 |
| L4.0-089 | TESTE | 2026-03-16 | 2026-03-17 | 2 | 4,34 | 2026 |
| L4.0-090 | TESTE | 2026-03-25 | 2026-03-26 | 2 | 4,32 | 2026 |
| L4.5-151 | TESTE | 2023-01-09 | 2023-01-30 | 22 | 7,23 | 2023 |
| L4.5-152 | TESTE | 2025-01-01 | 2025-01-01 | 1 | 4,66 | 2025 |
| L4.5-153 | TESTE | 2025-01-12 | 2025-01-14 | 3 | 4,96 | 2025 |
| L4.5-154 | TESTE | 2026-01-26 | 2026-01-26 | 1 | 4,76 | 2026 |
| L5.0-205 | TESTE | 2023-01-09 | 2023-01-15 | 7 | 7,23 | 2023 |
| L5.0-206 | TESTE | 2023-01-27 | 2023-01-29 | 3 | 5,54 | 2023 |

## 2. Classificação por par (P1, todas as origens)

| Cota (m) | h | Modelo | Pares com evento obs. | TP | FP | FN | Precisão | Recall | F1 | Falsos alertas/100 pares |
|---|---|---|---|---|---|---|---|---|---|---|
| 4,0 | 1 | Persistência | 66 | 40,0 | 26,0 | 26,0 | 60,6% | 60,6% | 60,6% | 1,9 |
| 4,0 | 1 | LSTM F4F2 A_clim | 66 | 45,0 | 14,0 | 21,0 | 76,3% | 68,2% | 72,0% | 1,0 |
| 4,0 | 1 | Ridge R-NP | 66 | 37,0 | 11,0 | 29,0 | 77,1% | 56,1% | 64,9% | 0,8 |
| 4,0 | 1 | TimesFM 2.5 P34-XReg | 66 | 35,0 | 10,0 | 31,0 | 77,8% | 53,0% | 63,1% | 0,7 |
| 4,0 | 3 | Persistência | 94 | 44,0 | 22,0 | 50,0 | 66,7% | 46,8% | 55,0% | 1,6 |
| 4,0 | 3 | LSTM F4F2 A_clim | 94 | 63,0 | 15,7 | 31,0 | 80,1% | 67,0% | 73,0% | 1,1 |
| 4,0 | 3 | Ridge R-NP | 94 | 55,0 | 14,0 | 39,0 | 79,7% | 58,5% | 67,5% | 1,0 |
| 4,0 | 3 | TimesFM 2.5 P34-XReg | 94 | 40,0 | 7,0 | 54,0 | 85,1% | 42,6% | 56,7% | 0,5 |
| 4,0 | 7 | Persistência | 137 | 46,0 | 20,0 | 91,0 | 69,7% | 33,6% | 45,3% | 1,5 |
| 4,0 | 7 | LSTM F4F2 A_clim | 137 | 73,0 | 19,0 | 64,0 | 79,4% | 53,3% | 63,7% | 1,4 |
| 4,0 | 7 | Ridge R-NP | 137 | 75,0 | 19,0 | 62,0 | 79,8% | 54,7% | 64,9% | 1,4 |
| 4,0 | 7 | TimesFM 2.5 P34-XReg | 137 | 41,0 | 8,0 | 96,0 | 83,7% | 29,9% | 44,1% | 0,6 |
| 4,0 | 15 | Persistência | 203 | 53,0 | 13,0 | 150,0 | 80,3% | 26,1% | 39,4% | 0,9 |
| 4,0 | 15 | LSTM F4F2 A_clim | 203 | 96,3 | 37,3 | 106,7 | 72,1% | 47,5% | 57,2% | 2,7 |
| 4,0 | 15 | Ridge R-NP | 203 | 101,0 | 52,0 | 102,0 | 66,0% | 49,8% | 56,7% | 3,8 |
| 4,0 | 15 | TimesFM 2.5 P34-XReg | 203 | 44,0 | 5,0 | 159,0 | 89,8% | 21,7% | 34,9% | 0,4 |
| 4,5 | 1 | Persistência | 21 | 13,0 | 8,0 | 8,0 | 61,9% | 61,9% | 61,9% | 0,6 |
| 4,5 | 1 | LSTM F4F2 A_clim | 21 | 16,0 | 8,0 | 5,0 | 66,7% | 76,2% | 71,1% | 0,6 |
| 4,5 | 1 | Ridge R-NP | 21 | 17,0 | 6,0 | 4,0 | 73,9% | 81,0% | 77,3% | 0,4 |
| 4,5 | 1 | TimesFM 2.5 P34-XReg | 21 | 14,0 | 5,0 | 7,0 | 73,7% | 66,7% | 70,0% | 0,4 |
| 4,5 | 3 | Persistência | 31 | 13,0 | 8,0 | 18,0 | 61,9% | 41,9% | 50,0% | 0,6 |
| 4,5 | 3 | LSTM F4F2 A_clim | 31 | 21,0 | 17,0 | 10,0 | 55,3% | 67,7% | 60,9% | 1,2 |
| 4,5 | 3 | Ridge R-NP | 31 | 20,0 | 6,0 | 11,0 | 76,9% | 64,5% | 70,2% | 0,4 |
| 4,5 | 3 | TimesFM 2.5 P34-XReg | 31 | 16,0 | 4,0 | 15,0 | 80,0% | 51,6% | 62,7% | 0,3 |
| 4,5 | 7 | Persistência | 51 | 15,0 | 6,0 | 36,0 | 71,4% | 29,4% | 41,7% | 0,4 |
| 4,5 | 7 | LSTM F4F2 A_clim | 51 | 31,3 | 18,0 | 19,7 | 63,5% | 61,4% | 62,5% | 1,3 |
| 4,5 | 7 | Ridge R-NP | 51 | 30,0 | 14,0 | 21,0 | 68,2% | 58,8% | 63,2% | 1,0 |
| 4,5 | 7 | TimesFM 2.5 P34-XReg | 51 | 17,0 | 3,0 | 34,0 | 85,0% | 33,3% | 47,9% | 0,2 |
| 4,5 | 15 | Persistência | 72 | 16,0 | 5,0 | 56,0 | 76,2% | 22,2% | 34,4% | 0,4 |
| 4,5 | 15 | LSTM F4F2 A_clim | 72 | 46,3 | 28,7 | 25,7 | 61,7% | 64,4% | 63,0% | 2,1 |
| 4,5 | 15 | Ridge R-NP | 72 | 46,0 | 35,0 | 26,0 | 56,8% | 63,9% | 60,1% | 2,6 |
| 4,5 | 15 | TimesFM 2.5 P34-XReg | 72 | 17,0 | 3,0 | 55,0 | 85,0% | 23,6% | 37,0% | 0,2 |
| 5,0 | 1 | Persistência | 10 | 6,0 | 4,0 | 4,0 | 60,0% | 60,0% | 60,0% | 0,3 |
| 5,0 | 1 | LSTM F4F2 A_clim | 10 | 9,0 | 5,3 | 1,0 | 63,0% | 90,0% | 74,1% | 0,4 |
| 5,0 | 1 | Ridge R-NP | 10 | 7,0 | 2,0 | 3,0 | 77,8% | 70,0% | 73,7% | 0,1 |
| 5,0 | 1 | TimesFM 2.5 P34-XReg | 10 | 7,0 | 2,0 | 3,0 | 77,8% | 70,0% | 73,7% | 0,1 |
| 5,0 | 3 | Persistência | 14 | 6,0 | 4,0 | 8,0 | 60,0% | 42,9% | 50,0% | 0,3 |
| 5,0 | 3 | LSTM F4F2 A_clim | 14 | 13,3 | 6,7 | 0,7 | 66,7% | 95,2% | 78,4% | 0,5 |
| 5,0 | 3 | Ridge R-NP | 14 | 12,0 | 4,0 | 2,0 | 75,0% | 85,7% | 80,0% | 0,3 |
| 5,0 | 3 | TimesFM 2.5 P34-XReg | 14 | 8,0 | 1,0 | 6,0 | 88,9% | 57,1% | 69,6% | 0,1 |
| 5,0 | 7 | Persistência | 22 | 6,0 | 4,0 | 16,0 | 60,0% | 27,3% | 37,5% | 0,3 |
| 5,0 | 7 | LSTM F4F2 A_clim | 22 | 15,3 | 6,7 | 6,7 | 69,8% | 69,7% | 69,7% | 0,5 |
| 5,0 | 7 | Ridge R-NP | 22 | 16,0 | 8,0 | 6,0 | 66,7% | 72,7% | 69,6% | 0,6 |
| 5,0 | 7 | TimesFM 2.5 P34-XReg | 22 | 8,0 | 1,0 | 14,0 | 88,9% | 36,4% | 51,6% | 0,1 |
| 5,0 | 15 | Persistência | 28 | 8,0 | 2,0 | 20,0 | 80,0% | 28,6% | 42,1% | 0,1 |
| 5,0 | 15 | LSTM F4F2 A_clim | 28 | 20,0 | 20,0 | 8,0 | 50,3% | 71,4% | 59,0% | 1,5 |
| 5,0 | 15 | Ridge R-NP | 28 | 23,0 | 11,0 | 5,0 | 67,6% | 82,1% | 74,2% | 0,8 |
| 5,0 | 15 | TimesFM 2.5 P34-XReg | 28 | 9,0 | 0,0 | 19,0 | 100,0% | 32,1% | 48,6% | 0,0 |

P1, todas as 1.369 origens por h (2023–2026). LSTM: média das 3 sementes (contagens fracionárias são médias, não contagens).

## 3. Antecipação de inícios de episódio (H = 15)

- **Origem preventiva:** D0−1 e D0 fora de episódio.
- **Alerta:** M_prev(D0,15) > cota.
- **C(k):** fração dos episódios elegíveis com alerta pelo menos k dias antes do início.
- **Falsas emissões:** alertas sem início de episódio na janela.

| Cota (m) | Modelo | Oport. preventivas | Alertas | Falsas emissões/100 oport. | Episódios elegíveis | Detectados | C(1) | C(3) | C(7) | C(15) | Antecedência mediana (d) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 4,0 | Persistência | 1280 | 0,0 | 0,0 | 10 | 0,0 | 0,0% | 0,0% | 0,0% | 0,0% | n/e |
| 4,0 | LSTM F4F2 A_clim | 1280 | 58,7 | 2,1 | 10 | 8,3 | 83,3% | 60,0% | 26,7% | 3,3% | 4,7 |
| 4,0 | Ridge R-NP | 1280 | 66,0 | 3,0 | 10 | 8,0 | 80,0% | 60,0% | 10,0% | 0,0% | 4,0 |
| 4,0 | TimesFM 2.5 P34-XReg | 1280 | 8,0 | 0,2 | 10 | 2,0 | 20,0% | 10,0% | 10,0% | 0,0% | 4,5 |
| 4,5 | Persistência | 1338 | 0,0 | 0,0 | 3 | 0,0 | 0,0% | 0,0% | 0,0% | 0,0% | n/e |
| 4,5 | LSTM F4F2 A_clim | 1338 | 48,3 | 1,9 | 3 | 3,0 | 100,0% | 66,7% | 66,7% | 0,0% | 8,3 |
| 4,5 | Ridge R-NP | 1338 | 52,0 | 2,3 | 3 | 2,0 | 66,7% | 66,7% | 33,3% | 0,0% | 9,5 |
| 4,5 | TimesFM 2.5 P34-XReg | 1338 | 2,0 | 0,0 | 3 | 0,0 | 0,0% | 0,0% | 0,0% | 0,0% | n/e |
| 5,0 | Persistência | 1357 | 0,0 | 0,0 | 1 | 0,0 | 0,0% | 0,0% | 0,0% | 0,0% | n/e |
| 5,0 | LSTM F4F2 A_clim | 1357 | 29,3 | 1,4 | 1 | 1,0 | 100,0% | 100,0% | 0,0% | 0,0% | 5,7 |
| 5,0 | Ridge R-NP | 1357 | 22,0 | 0,7 | 1 | 1,0 | 100,0% | 100,0% | 100,0% | 0,0% | 10,0 |
| 5,0 | TimesFM 2.5 P34-XReg | 1357 | 2,0 | 0,0 | 1 | 1,0 | 100,0% | 0,0% | 0,0% | 0,0% | 2,0 |

H = 15, P1. LSTM: média das sementes. n/e = não estimável (sem episódio elegível ou sem detecção).

## 4. Leitura

- **Persistência:** numa origem preventiva, o último nível conhecido está abaixo da cota; por isso a persistência quase nunca alerta e tem C(k) = 0 por construção. A comparação útil é entre LSTM, Ridge e TimesFM.
- **Base pequena:** há poucos episódios por cota. Cada episódio muda C(k) em grandes saltos. Não há teste de hipótese, e as comparações entre modelos são só descritivas.
- **Denominadores:** as falsas emissões e a detecção dependem do denominador; os dois aparecem nas tabelas.
- **Sem garantia:** nenhuma certificação de segurança ou desempenho operacional.
- **Dossiê técnico:** o critério p95 pré-holdout da F7 (3 episódios) fica preservado nos artefatos F7. As tabelas por ano, os outros H e a estação chuvosa estão na planilha (aba 04) e nos CSV auxiliares.
