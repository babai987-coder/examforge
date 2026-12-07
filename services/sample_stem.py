"""Original 30-question Machine Learning, Deep Learning & Neural Network STEM Sample Set (Format V1.2)."""

from __future__ import annotations

import json

from services.importers.markdown_importer import parse_markdown

SAMPLE_STEM_V1_2_MD = r"""FORMAT: V1.2
EXAM TITLE: ExamForge ML, Deep Learning & Neural Networks (30 Q Sample)
EXAM TYPE: 1h
MARKS PER CORRECT: 4
NEGATIVE MARKING: 1
SUBMIT UNLOCK: 0

## Machine Learning Foundations
### Optimization

Q1. Which gradient descent variant adapts per-parameter learning rates using first and second bias-corrected moment estimates? {type=mcq difficulty=Easy tags="optimizer,adam" year=2025 source="ExamForge Bank"}
A) Plain SGD
B) Momentum SGD
C) Adam
D) Perceptron Rule

Q2. Select ALL true statements about L2 weight decay regularization $\lambda \|w\|_2^2$ (vs L1): {type=msq difficulty=Medium tags="regularization,l2"}
A) Adds term $2\lambda w$ to the gradient before each step
B) Penalizes large weights quadratically
C) Encourages strictly exact zero weights more strongly than L1
D) Equivalent to a zero-mean Gaussian prior on weights under MAP

Q3. What is the learning rate in decimal equivalent to $0.015\%$ ($1.5 \times 10^{-4}$)? {type=tita answer_kind=number difficulty=Easy tags="lr,sci-notation"}

Q4. Compute the cross-entropy loss $-\ln(0.5)$ rounded to 3 significant figures (`0.693 [SigFigs: 3]`). {type=tita answer_kind=number difficulty=Medium tags="loss,entropy"}

Q5. Name three optimizers that store historical squared gradient statistics (`SGD` does not). {type=tita answer_kind=set difficulty=Medium tags="optimizer,sets"}

Q6. Softmax temperature $\tau \to 0^+$ makes the output distribution approach a one-hot argmax vector. {type=tf difficulty=Easy tags="softmax"}
A) True
B) False

### Bias-Variance & Metrics

Q7. Consider the confusion matrix below from a binary fraud detector:
```confusion
{"title":"Fraud Detector Validation Confusion Matrix","labels":["Fraud","Legit"],"matrix":[[45,5],[10,140]]}
```
Compute Precision on the **Fraud** class as a percentage or decimal (`45 / 55`). {type=tita answer_kind=number difficulty=Medium tags="metrics,precision"}

Q8. Compare MSE vs Huber loss with respect to heavy-tailed outliers. {type=short_answer marks=4 word_min=20 word_max=140 difficulty=Medium tags="loss,outliers"}
Model answer: MSE grows quadratically with error magnitude and amplifies outlier gradients, whereas Huber loss behaves quadratically near zero and linearly beyond threshold $\delta$, bounding gradient magnitude for extreme outliers.
Rubric:
- Contrast quadratic growth of MSE vs linear tail of Huber (2m) [keywords: quadratic, linear, outlier]
- Mention bounded gradient / delta threshold effect (2m) [keywords: gradient, delta]

Q9. In binary classification, a model that costs ₹5 and $10 per false negative achieves PR-AUC 0.88 on imbalanced data with 1% positives. In ____ evaluation, Precision-Recall curves are generally more informative than ROC curves when negative examples vastly outnumber positives. {type=fill_blank difficulty=Easy tags="roc,pr-auc"}

## Deep Learning
### CNN / Pooling

:::group title="Residual Block Feature Map Context (Q10-Q12)"
Consider a batch of $N=32$ feature maps $X \in \mathbb{R}^{32 \times 64 \times 28 \times 28}$ entering a residual stage:
```python
class ResStage(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv = nn.Conv2d(64, 128, kernel_size=3, stride=2, padding=1, bias=False)
        self.bn = nn.BatchNorm2d(128)
```
:::

Q10. Trace the output tensor shape of `self.conv(x)` as a 4-tuple `(N, C, H, W)`. {type=tita answer_kind=tuple difficulty=Medium tags="cnn,shapes"}

Q11. How many trainable weights (excluding BatchNorm parameters) exist in `self.conv` ($64 \times 128 \times 3 \times 3$)? {type=tita answer_kind=number difficulty=Medium tags="cnn,parameters"}

Q12. Explain why residual skip connections $y = \mathcal{F}(x) + x$ ease optimization in very deep networks. {type=short_answer marks=4 word_min=25 word_max=160 difficulty=Medium tags="resnet,gradients"}
Model answer: Skip connections create a direct identity path $\frac{\partial y}{\partial x} = \frac{\partial \mathcal{F}}{\partial x} + I$, so backward gradients flow unimpeded to early layers without vanishing exponentially across depth.
Rubric:
- Show additive identity gradient term $\frac{\partial y}{\partial x} = \dots + I$ (2m) [keywords: identity, gradient]
- Connect to mitigation of vanishing gradients / degradation (2m) [keywords: vanishing, deep]

Q13. What is the output spatial width when a $32 \times 32$ input passes through `nn.MaxPool2d(kernel_size=2, stride=2)`? {type=tita answer_kind=number difficulty=Easy tags="cnn,pooling"}

Q14. Given kernel $K = \begin{bmatrix}1 & 0\\ 0 & 1\end{bmatrix}$ and input patch $P = \begin{bmatrix}2 & 3\\ 4 & 5\end{bmatrix}$ scaled by $1$, output the resulting $2 \times 2$ matrix of elementwise product $K \odot P$ as a matrix `[[2,0],[0,5]]`. {type=tita answer_kind=matrix difficulty=Easy tags="matrices,cnn"}

Q15. What does the following NumPy snippet print (`x = np.array([[1, 2], [3, 4]])`)?
```python
import numpy as np
x = np.array([[1, 2], [3, 4]])
# A) decoy comment inside code block
print(int(np.trace(x @ x.T)))
```
{type=tita answer_kind=number difficulty=Medium tags="numpy,linalg"}

### Transformers & Attention

Q16. Inspect the self-attention diagram:
```mermaid
flowchart LR
X[Tokens] --> Q[Linear Wq]
X --> K[Linear Wk]
X --> V[Linear Wv]
Q --> Dot[Scaled Dot Product]
K --> Dot
Dot --> Soft[Softmax]
Soft --> Mul[Weighted Sum]
V --> Mul
```
For query and key dimension $d_k = 64$, by what scalar factor are dot products divided before softmax ($\sqrt{d_k}$)? {type=tita answer_kind=number difficulty=Easy tags="transformers,attention"}

Q17. Derive why scaled dot-product attention divides $QK^\top$ by $\sqrt{d_k}$ and describe the effect on softmax gradients when $d_k$ is large. {type=long_answer marks=6 word_min=45 word_max=280 difficulty=Hard tags="transformers,attention,derivation"}
Model answer: If entries of $q, k \in \mathbb{R}^{d_k}$ are independent zero-mean unit-variance random variables, then $\mathbb{E}[q\cdot k]=0$ and $\text{Var}(q\cdot k) = \sum_{i=1}^{d_k} \text{Var}(q_i k_i) = d_k$. Without scaling, magnitude grows as $\sqrt{d_k}$, pushing softmax inputs into saturated tails where Jacobian entries $\text{diag}(p)-pp^\top$ vanish near zero. Dividing by $\sqrt{d_k}$ restores unit variance and keeps gradients healthy.
Rubric:
- Compute variance of dot product equals d_k under independence (2m) [keywords: variance, d_k]
- Show large logits saturate softmax and shrink gradients (2m) [keywords: softmax, saturate, vanishing]
- Explain division by sqrt(d_k) restores unit variance (2m) [keywords: sqrt, unit variance]

Q18. Which architecture component injects token order into non-recurrent Transformer encoders? {type=mcq difficulty=Easy tags="transformers,positional"}
A) Batch Normalization
B) Positional Encoding / RoPE
C) Global Average Pooling
D) Dropout

Q19. Causal (autoregressive) decoder self-attention masks future positions $j > i$ by setting upper-triangular attention logits to ____ before softmax. {type=fill_blank difficulty=Easy tags="transformers,masking"}

Q20. Compare LayerNorm and BatchNorm with respect to batch-size dependence and sequence padding in NLP models. {type=short_answer marks=4 word_min=20 word_max=150 difficulty=Medium tags="normalization,layernorm"}
Model answer: BatchNorm normalizes across the batch dimension and degrades for tiny batches or variable-length sequences, whereas LayerNorm computes statistics independently per token across feature channels, remaining invariant to batch size.
Rubric:
- Identify normalization axis differences (batch vs per-token features) (2m) [keywords: batch, feature]
- Note independence from batch size and sequence length (2m) [keywords: batch size, sequence]

### Training Dynamics & Curves

Q21. Examine the training vs validation loss chart below:
```chart
{"type":"line","title":"Epoch vs Loss (Log Scale)","xLabel":"Epoch","yLabel":"Cross-Entropy Loss","yScale":"logarithmic","labels":["1","5","10","15","20","25"],"datasets":[{"label":"Train Loss","data":[1.8,0.75,0.28,0.09,0.03,0.01]},{"label":"Val Loss","data":[1.85,0.82,0.41,0.44,0.68,0.95]}]}
```
Around which epoch does validation loss reach its minimum before overfitting begins? {type=tita answer_kind=number difficulty=Easy tags="training,overfitting"}

Q22. Which interventions directly mitigate the divergence seen after Epoch 10 above? {type=msq difficulty=Medium tags="overfitting,regularization"}
A) Early stopping around Epoch 10
B) Increasing weight decay / dropout
C) Removing validation split
D) Data augmentation

## Graph Neural Networks
### Message Passing

Q23. Inspect the directed message-passing computation graph:
```graph
{"directed":true,"layout":"layers","caption":"2-Hop Neighborhood Aggregation Graph","nodes":[{"id":"v1","label":"v1","layer":0},{"id":"v2","label":"v2","layer":0},{"id":"h","label":"Hidden","layer":1},{"id":"out","label":"Out","layer":2}],"edges":[{"from":"v1","to":"h","weight":"0.5"},{"from":"v2","to":"h","weight":"0.5"},{"from":"h","to":"out","weight":"1.0"}]}
```
In standard $L$-layer message passing without skip connections, nodes gather information from their ____-hop neighborhood. {type=fill_blank difficulty=Easy tags="gnn,message-passing"}

Q24. Using the graph table below, compute the unnormalized degree sum of node `h` (incoming + outgoing edges = 3).
| Node | In-Degree | Out-Degree |
|---|---|---|
| v1 | 0 | 1 |
| v2 | 0 | 1 |
| h | 2 | 1 |
| out | 1 | 0 |
What is the total degree of node `h`? {type=tita answer_kind=number difficulty=Easy tags="gnn,graphs"}

Q25. Select all permutation-equivariant vs permutation-invariant properties in GNNs: {type=msq difficulty=Hard tags="gnn,equivariance"}
A) Sum/mean pooling over all node embeddings produces a permutation-invariant graph vector
B) Stack of node-wise MLP + symmetric neighborhood sum is permutation-equivariant
C) Flattening raw adjacency rows arbitrarily gives permutation invariance
D) Graph Attention (GAT) weights depend only on node pairs and neighborhood set

## Sequence Models & Deployment
### Inference & Latency

Q26. Look at measured inference latencies across batch configurations:
```chart
{"type":"bar","title":"Batch Size vs Latency (ms)","xLabel":"Batch Size","yLabel":"Latency (ms)","labels":["1","8","32","64"],"datasets":[{"label":"Latency ms","data":[4,11,28,52]}]}
```
For Batch Size 8, latency is `11 ms`. Enter the latency per sample (in ms) at batch size 8 (`11 / 8 = 1.375`). {type=tita answer_kind=number difficulty=Medium tags="latency,inference"}

Q27. Why does mixed-precision (`FP16`/`BF16`) training typically combine lower-precision forward passes with an `FP32` master copy of weights? {type=short_answer marks=4 word_min=20 word_max=140 difficulty=Medium tags="fp16,mixed-precision"}
Model answer: Small gradient updates can underflow to zero when rounded directly into FP16 weights; retaining an FP32 master copy preserves numerical precision across optimizer accumulation steps alongside loss scaling.
Rubric:
- Explain weight-update underflow in 16-bit precision (2m) [keywords: underflow, precision]
- Mention FP32 master weights / loss scaling (2m) [keywords: master, scaling]

Q28. Weight quantization from `FP32` (4 bytes) to `INT8` (1 byte) shrinks model parameter memory by what factor? {type=tita answer_kind=number difficulty=Easy tags="quantization,memory"}

Q29. In beam search decoding with beam width $k=1$, the decoding algorithm reduces strictly to greedy decoding. {type=tf difficulty=Easy tags="decoding,beam-search"}
A) True
B) False

Q30. Write a complete analysis comparing Encoder-only, Decoder-only, and Encoder-Decoder Transformers for pretraining objectives and downstream inference complexity (KV cache impact). {type=long_answer marks=6 word_min=50 word_max=320 difficulty=Hard tags="transformers,llm,kv-cache"}
Model answer: Encoder-only models (e.g., BERT-style) use bidirectional masked language modeling, making them strong for classification and retrieval but lacking autoregressive generation. Decoder-only models use causal next-token prediction and reuse past keys/values via a KV cache of $O(L \cdot d)$ per token for efficient $O(1)$ per-step projection reuse. Encoder-decoder models attend bidirectionally over source tokens via cross-attention and autoregressively generate target tokens, adding cross-attention KV memory.
Rubric:
- Contrast pretraining objectives (MLM vs causal LM vs seq2seq) (2m) [keywords: masked, causal, autoregressive]
- Explain KV cache role and memory/latency tradeoff (2m) [keywords: KV cache, memory]
- Discuss bidirectional vs unidirectional attention mask structure (2m) [keywords: bidirectional, causal mask]

=== ANSWER KEY ===
1. C
2. A,B,D
3. 0.00015 | 1.5e-4
4. 0.693 [SigFigs: 3]
5. Adam | AdamW | RMSprop | Adagrad ;unordered
6. A
7. 0.818 ±0.01 | 81.82% ±1
10. (32, 128, 14, 14)
11. 73728
13. 16
14. [[2, 0], [0, 5]]
15. 30
16. 8
19. -inf | negative infinity
21. 10
22. A,B,D
23. L
24. 3
25. A,B,D
26. 1.375 ±0.01
28. 4
29. A
9. imbalanced

=== SOLUTIONS ===
S1. Answer: C. Adam keeps running exponentially weighted averages of gradients and squared gradients with bias correction.
S2. Answer: A,B,D. L2 shrinks weights smoothly toward zero (dense small values) rather than exact sparsity induced by L1.
S3. Answer: 0.00015 | 1.5e-4. $0.015\% = 0.015 / 100 = 1.5 \times 10^{-4}$.
S4. Answer: 0.693. $\ln(2) \approx 0.69315$, which rounds to 0.693 at 3 significant figures.
S5. Answer: Adam | AdamW | RMSprop | Adagrad ;unordered. SGD tracks velocity at most, not second moments.
S6. Answer: A. Near-zero temperature concentrates mass on the largest logit.
S7. Answer: 0.818. $\text{Precision} = TP / (TP + FP) = 45 / (45 + 10) = 45/55 \approx 0.8182$.
S10. Answer: (32, 128, 14, 14). Out channels become 128 and spatial dims halve: $\lfloor(28 + 2 - 3)/2\rfloor + 1 = 14$.
S11. Answer: 73728. $64 \times 128 \times 3 \times 3 = 73{,}728$ weights (`bias=False`).
S13. Answer: 16. $32 / 2 = 16$.
S14. Answer: [[2, 0], [0, 5]]. Elementwise Hadamard product zeroes off-diagonal elements.
S15. Answer: 30. $\text{tr}(XX^\top) = \|X\|_F^2 = 1^2 + 2^2 + 3^2 + 4^2 = 30$.
S16. Answer: 8. $\sqrt{64} = 8$.
S19. Answer: -inf. $\exp(-\infty) = 0$ prevents attending to future tokens.
S21. Answer: 10. Validation loss bottoms out at Epoch 10 (`0.41`) and rises afterward.
S22. Answer: A,B,D. Stopping earlier, regularizing, and augmenting reduce variance/overfitting.
S23. Answer: L. Each message-passing layer expands receptive field by 1 hop.
S24. Answer: 3. Total degree = in-degree (2) + out-degree (1) = 3.
S25. Answer: A,B,D. Flattening an arbitrary node ordering is not permutation-invariant.
S26. Answer: 1.375. $11\text{ ms} / 8 = 1.375\text{ ms}$.
S28. Answer: 4. 32 bits / 8 bits = 4x reduction.
S29. Answer: A. Beam size 1 selects only the single top hypothesis per step.
S9. Answer: imbalanced. Precision-Recall stays sensitive to true positive precision under class skew.
"""


def get_sample_stem_markdown() -> str:
    return SAMPLE_STEM_V1_2_MD


def get_sample_stem_json_bytes() -> bytes:
    parsed = parse_markdown(SAMPLE_STEM_V1_2_MD, filename="ExamForge_Sample_V1_2_ML_DL_30Q.md")
    payload = {
        "schema_version": "1.2",
        "format": "examforge_v1_2",
        "exam": parsed["exam_meta"],
        "groups": parsed["groups"],
        "questions": parsed["questions"],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")


def build_sample_v1_2_pdf_bytes() -> bytes:
    """Render clean multi-page Format V1.2 PDF from the original 30Q STEM bank using PyMuPDF."""
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    y = 44.0
    for line in SAMPLE_STEM_V1_2_MD.splitlines():
        if y > page.rect.height - 44:
            page = doc.new_page()
            y = 44.0
        safe_line = line.encode("latin-1", errors="replace").decode("latin-1")
        page.insert_text((36, y), safe_line[:110], fontname="helv", fontsize=8.5)
        y += 11.5
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes

