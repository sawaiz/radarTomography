"""Run only independent finalist checks. Preserve each completed result."""
from optimize import pool
if __name__=='__main__':
 pool([('disk20',dict(diameter=33.3,feed=7.5,div=20)),('square2',dict(square=28.7,feed=7.6,div=16))],n=2)
