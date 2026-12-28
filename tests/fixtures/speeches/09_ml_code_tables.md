## Confusion Matrix

```python
def f1(p, r):
    return 2 * p * r / (p + r)
```

| Metric | Value |
|---|---|
| Precision | 0.90 |
| Recall | 0.80 |

Loss uses $L = -y \log(\hat{y})$.