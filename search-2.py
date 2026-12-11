from helpers import CostFunction

DOOMED = 10**9


class Cost(CostFunction):
    name = "my_team"

    _board = None

    def _learn_board(self, state, board, N):
        """Facts that never change during one puzzle (geometry only, no answers)."""
        self._board = board
        rows, cols = state.rows, state.cols
        cells = [(r, c) for r in range(rows) for c in range(cols)]
        index = {cell: i for i, cell in enumerate(cells)}
        self._cells = cells
        self._index = index
        nb = [tuple(index[m] for m in state.neighbours(cell)) for cell in cells]
        self._nb = nb
        self._dark = [(r + c) & 1 for r, c in cells]
        self._edge = [r == 0 or c == 0 or r == rows - 1 or c == cols - 1 for r, c in cells]
        self._cell_of = [None] + [index[state.cell_of(q)] for q in range(1, N + 1)]
        num = [0] * len(cells)
        for q in range(1, N + 1):
            num[self._cell_of[q]] = q
        self._num = num
        # edge ids so "cut" can be a flat bytearray instead of a set of pairs
        eid = {}
        nbe = []
        for c in range(len(cells)):
            ids = []
            for m in nb[c]:
                key = (c, m) if c < m else (m, c)
                if key not in eid:
                    eid[key] = len(eid)
                ids.append(eid[key])
            nbe.append(tuple(ids))
        self._nbe = nbe
        self._nbp = [tuple(zip(nb[c], nbe[c])) for c in range(len(cells))]
        self._n_edges = len(eid)

    def cost(self, state):
        if state.is_solved:
            return -DOOMED

        N = state.n_numbers
        cell_of_q = state.cell_of
        board = (state.rows, state.cols, tuple(cell_of_q(q) for q in range(1, N + 1)))
        if board != self._board:
            self._learn_board(state, board, N)
        nb = self._nb
        num = self._num
        cell_of = self._cell_of
        dark = self._dark
        cells = self._cells
        n_cells = len(cells)

        head = self._index[state.head]
        final_cell = cell_of[N]
        if head == final_cell:                          # reached the end too early
            return DOOMED
        is_visited = state.is_visited
        empty = [0 if is_visited(cell) else 1 for cell in cells]
        n_empty = n_cells - state.cells_visited

        # ---- cheap degree scan: every empty cell needs 2 open sides (final needs 1) ----
        deg = [0] * n_cells
        for c in range(n_cells):
            if empty[c]:
                k = 0
                for m in nb[c]:
                    if empty[m] or m == head:
                        k += 1
                if k < (1 if c == final_cell else 2):
                    return DOOMED
                deg[c] = k
        k = 0
        for m in nb[head]:
            k += empty[m]
        if k == 0:
            return DOOMED
        deg[head] = k

        room = tight = 0
        for n in nb[head]:
            if not empty[n]:
                continue
            free = deg[n] - 1                           # its empty sides (head excluded)
            room += free
            if free == 1 and n != final_cell:
                tight += 1
        if tight >= 2:
            return DOOMED

        # ---- articulation points (iterative Tarjan with flat arrays) ----
        big = N + 1
        disc = [-1] * n_cells
        low = [0] * n_cells
        has_final = [0] * n_cells
        lo_num = [big] * n_cells
        n_in = [0] * n_cells
        size = [0] * n_cells
        n_dark = [0] * n_cells
        par = [-1] * n_cells
        ptr = [0] * n_cells
        disc[head] = 0
        counter = 1
        head_branches = 0
        walk = [head]
        while walk:
            cell = walk[-1]
            parent = par[cell]
            nbc = nb[cell]
            i = ptr[cell]
            lc = len(nbc)
            child = -1
            while i < lc:
                m = nbc[i]
                i += 1
                if m == parent or (m != head and not empty[m]):
                    continue
                dm = disc[m]
                if dm >= 0:
                    if dm < low[cell]:
                        low[cell] = dm
                    continue
                child = m
                break
            ptr[cell] = i
            if child >= 0:
                disc[child] = low[child] = counter
                counter += 1
                q = num[child]
                if q:
                    lo_num[child] = q
                    n_in[child] = 1
                if child == final_cell:
                    has_final[child] = 1
                size[child] = 1
                n_dark[child] = dark[child]
                par[child] = cell
                walk.append(child)
                continue
            walk.pop()
            if parent < 0:
                continue
            if parent == head:
                head_branches += 1
                if head_branches > 1:                   # head splits the empty space
                    return DOOMED
                continue
            if low[cell] >= disc[parent]:               # cell's subtree hangs off one door
                if not has_final[cell]:
                    return DOOMED
                inside = n_in[cell]
                if lo_num[cell] != N - inside + 1:
                    return DOOMED
                if num[parent] and num[parent] != N - inside:
                    return DOOMED
                start = 1 - dark[parent]
                L = size[cell]
                have = n_dark[cell] if start else L - n_dark[cell]
                if have != (L + 1) // 2:
                    return DOOMED
                if dark[final_cell] != (start if L & 1 else 1 - start):
                    return DOOMED
            if low[cell] < low[parent]:
                low[parent] = low[cell]
            if has_final[cell]:
                has_final[parent] = 1
            if lo_num[cell] < lo_num[parent]:
                lo_num[parent] = lo_num[cell]
            n_in[parent] += n_in[cell]
            size[parent] += size[cell]
            n_dark[parent] += n_dark[cell]

        if counter - 1 < n_empty:                       # some empty cells unreachable
            return DOOMED
        last_number = state.last_number
        if not self._forced_steps_ok(head, final_cell, self._nbp, self._n_edges,
                                     empty, deg, n_empty, num, last_number):
            return DOOMED

        # ---- consecutive numbers must still be joinable through number-free space ----
        next_number = state.next_number
        area = [-1] * n_cells
        n_areas = 0
        for c0 in range(n_cells):
            if area[c0] >= 0 or not empty[c0] or num[c0]:
                continue
            area[c0] = n_areas
            todo = [c0]
            while todo:
                c = todo.pop()
                for m in nb[c]:
                    if area[m] < 0 and empty[m] and not num[m]:
                        area[m] = n_areas
                        todo.append(m)
            n_areas += 1
        start = head
        start_areas = {area[m] for m in nb[start]} - {-1}
        for q in range(next_number, N + 1):
            target = cell_of[q]
            target_areas = {area[m] for m in nb[target]} - {-1}
            if target not in nb[start] and not (start_areas & target_areas):
                return DOOMED
            start, start_areas = target, target_areas

        # ---- score (unchanged) ----
        hr, hc = cells[head]
        nr, nc = cells[cell_of[next_number]]
        lr, lc = cells[cell_of[last_number]]
        pace = (n_cells - n_empty) / n_cells
        if N > 1:
            pace -= (last_number - 1) / (N - 1)
        cost = 5 * n_empty
        cost += 40 * room
        cost += 80 * abs(pace)
        cost += 8 * (abs(hr - lr) + abs(hc - lc))
        cost += 6 * (abs(hr - nr) + abs(hc - nc))
        if tight == 1:
            cost -= 0.7
        if self._edge[head]:
            cost -= 0.15
        if next_number < N:
            fr, fc = cells[final_cell]
            cost -= 0.25 * (abs(hr - fr) + abs(hc - fc))
        return cost

    @staticmethod
    def _forced_steps_ok(head, final_cell, nbp, n_edges, empty, deg, n_empty, num, last_number):
        """Cells with exactly as many open sides as they need must use all of them;
        cells that already have all their links must drop the rest. Propagate."""
        n = len(empty)
        cut = bytearray(n_edges)
        used = [None] * n
        group = list(range(n))
        info = {}
        todo = []
        for c in range(n):
            if empty[c]:
                if deg[c] == (1 if c == final_cell else 2):
                    todo.append(c)
            elif c == head and deg[c] == 1:
                todo.append(c)
        pop = todo.pop
        push = todo.append
        while todo:
            c = pop()
            w = 1 if c == head or c == final_cell else 2
            if c == head:
                sides = [m for m, e in nbp[c] if empty[m] and not cut[e]]
            else:
                sides = [m for m, e in nbp[c] if (empty[m] or m == head) and not cut[e]]
            forced = used[c] or ()
            ls = len(sides)
            lf = len(forced)
            if ls < w or lf > w:
                return False
            if lf == w and ls > w:
                for m, e in nbp[c]:
                    if m in sides and m not in forced:
                        cut[e] = 1
                        push(m)
            elif ls == w and lf < w:
                for m in sides:
                    if m in forced:
                        continue
                    # find roots of both chains (with path compression)
                    a = c
                    while group[a] != a:
                        a = group[a]
                    x = c
                    while x != a:
                        group[x], x = a, group[x]
                    b = m
                    while group[b] != b:
                        b = group[b]
                    x = m
                    while x != b:
                        group[x], x = b, group[x]
                    if a == b:
                        return False                    # would close a loop
                    ia = info.get(a)
                    if ia is None:
                        q = last_number if c == head else num[c]
                        ia = [1, q, q, 1] if q else [1, 10**6, -1, 0]
                    ib = info.get(b)
                    if ib is None:
                        q = last_number if m == head else num[m]
                        ib = info[b] = [1, q, q, 1] if q else [1, 10**6, -1, 0]
                    group[a] = b
                    ib[0] += ia[0]
                    if ia[1] < ib[1]:
                        ib[1] = ia[1]
                    if ia[2] > ib[2]:
                        ib[2] = ia[2]
                    ib[3] += ia[3]
                    if ib[3] and ib[2] - ib[1] + 1 != ib[3]:
                        return False                    # numbers out of order on a chain
                    uc = used[c]
                    if uc is None:
                        uc = used[c] = []
                    uc.append(m)
                    um = used[m]
                    if um is None:
                        used[m] = [c]
                    else:
                        um.append(c)
                    forced = uc
                    push(m)
                push(c)
        if group[head] != head or group[final_cell] != final_cell:
            r = head
            while group[r] != r:
                r = group[r]
            f = final_cell
            while group[f] != f:
                f = group[f]
            if r == f and info[r][0] < n_empty + 1:
                return False                            # head joined to end too early
        return True
