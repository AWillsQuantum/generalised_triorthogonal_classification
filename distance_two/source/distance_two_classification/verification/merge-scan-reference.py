"""Frozen original global Pareto scan for independent regression comparison."""
def add_frontier(frontier,row):
    if row['d_Z']!=2:
        raise ValueError('Non-distance-two protocol')
    costs=('n','N','w')
    key=row['output_id']
    if any(old['output_id']==key and all(old[c]<=row[c] for c in costs) for old in frontier):
        return
    frontier[:]=[old for old in frontier if old['output_id']!=key or not all(row[c]<=old[c] for c in costs)]
    frontier.append(row)
