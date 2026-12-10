import pandas as pd
import numpy as np

def _json(x):
    if isinstance(x,dict): return {str(k):_json(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [_json(v) for v in x]
    if x is None or x is pd.NA or x is pd.NaT: return None
    if isinstance(x,pd.Timestamp): return x.isoformat()
    if isinstance(x,np.generic): return _json(x.item())
    if isinstance(x,float) and not np.isfinite(x): return None
    return x
