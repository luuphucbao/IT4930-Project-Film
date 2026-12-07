# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/fptree.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Tự cài đặt cấu trúc cây tiền tố FP-Tree tiết kiệm bộ nhớ, bảng header và các tiện ích xuất bảng node, thống kê tỷ số nén.
# ==============================================================================
import pandas as pd

class FPNode:
    # __slots__ bỏ dict thuộc tính của mỗi object -> tiết kiệm RAM khi cây có hàng triệu node
    __slots__ = ("node_id", "item", "count", "parent", "children", "depth")

    # Khởi tạo một nút trên cây FP-Tree với mã định danh, mục phim, nút cha và độ sâu.
    def __init__(self, node_id, item, parent, depth):
        self.node_id = node_id
        self.item = item
        self.count = 0
        self.parent = parent
        self.children = {}
        self.depth = depth

# [P08-CUSTOM-FPTREE] Tự cài đặt cây tiền tố FP-Tree tiết kiệm RAM (__slots__), bảng header & đo tỷ số nén cây
class FPTree:
    # Quét tập giao dịch để lọc item đạt ngưỡng min_support, dựng cây FP-Tree và lập bảng header theo tần suất giảm dần.
    def __init__(self, transactions, min_support):
        n = len(transactions)
        min_count = min_support * n

        counts = {}
        for t in transactions:
            for item in set(t):
                counts[item] = counts.get(item, 0) + 1
        frequent = {i: c for i, c in counts.items() if c >= min_count}
        self.order = sorted(frequent, key=lambda i: (-frequent[i], i))
        rank = {item: r for r, item in enumerate(self.order)}

        self.root = FPNode(0, None, None, 0)    # node_id 0 = gốc; các node thật đánh số từ 1
        self.nodes = []
        self.node_count_per_item = {i: 0 for i in self.order}
        self.total_occurrences = 0
        for t in transactions:
            items = sorted([i for i in set(t) if i in rank], key=lambda i: rank[i])
            self.total_occurrences += len(items)
            node = self.root
            for item in items:
                if item not in node.children:
                    child = FPNode(len(self.nodes) + 1, item, node, node.depth + 1)
                    node.children[item] = child
                    self.nodes.append(child)
                    self.node_count_per_item[item] += 1
                node = node.children[item]
                node.count += 1

        self.n_transactions = n
        self.header = pd.DataFrame({
            "item": self.order,
            "support_count": [frequent[i] for i in self.order],
            "support": [frequent[i] / n for i in self.order],
            "node_count": [self.node_count_per_item[i] for i in self.order],
            "order_rank": range(1, len(self.order) + 1),
        })

    # Xuất danh sách nút của cây thành DataFrame (có thể giới hạn theo max_depth để phục vụ trực quan hóa).
    def nodes_table(self, max_depth=None):
        """Bảng node của cây: node_id, parent_id (0 = gốc), item, count, depth.

        max_depth chỉ giữ các tầng đầu (P10 chỉ vẽ 3-4 tầng); None = toàn bộ cây.
        """
        nodes = self.nodes if max_depth is None else [nd for nd in self.nodes if nd.depth <= max_depth]
        return pd.DataFrame({
            "node_id": [nd.node_id for nd in nodes],
            "parent_id": [nd.parent.node_id for nd in nodes],
            "item": [nd.item for nd in nodes],
            "count": [nd.count for nd in nodes],
            "depth": [nd.depth for nd in nodes],
        })

    # Trả về từ điển thống kê cấu trúc cây gồm số giao dịch, số item, số nút, độ sâu tối đa và tỷ số nén.
    def stats(self):
        return {
            "n_transactions": self.n_transactions,
            "n_items": len(self.order),
            "n_nodes": len(self.nodes),
            "max_depth": max((nd.depth for nd in self.nodes), default=0),
            "total_item_occurrences": self.total_occurrences,
            "compression_ratio": round(len(self.nodes) / max(self.total_occurrences, 1), 3),
        }

    # In đệ quy cấu trúc cây FP-Tree ra màn hình theo thứ tự số đếm giảm dần đến độ sâu max_depth.
    def print_tree(self, node=None, max_depth=3, indent=""):
        node = node or self.root
        for child in sorted(node.children.values(), key=lambda c: -c.count):
            print(f"{indent}{child.item} ({child.count})")
            if child.depth < max_depth:
                self.print_tree(child, max_depth, indent + "    ")

# Kiểm thử nhanh cài đặt FPTree trên ví dụ 5 giao dịch tính tay và đối chiếu thứ tự header, số nút, tỷ số nén.
def toy_check():
    """Ví dụ 5 giao dịch tính tay: 4 item phổ biến (B, E, A, C), 6 node, độ sâu 4, nén 6/15 = 0.4."""
    toy = [
        ["A", "B", "D"],
        ["B", "C", "E"],
        ["A", "B", "C", "E"],
        ["B", "E"],
        ["A", "B", "C", "E"],
    ]
    toy_tree = FPTree(toy, min_support=0.4)
    print(toy_tree.header, "\n")
    toy_tree.print_tree(max_depth=5)
    print("\n", toy_tree.nodes_table(), "\n")
    stats = toy_tree.stats()
    print(stats)
    assert list(toy_tree.header["item"]) == ["B", "E", "A", "C"]
    assert list(toy_tree.header["support_count"]) == [5, 4, 3, 3]
    assert stats["n_nodes"] == 6 and stats["max_depth"] == 4 and stats["total_item_occurrences"] == 15
    assert stats["compression_ratio"] == 0.4


if __name__ == "__main__":
    import argparse
    import time

    from .config import FACT_MOVIE_RATINGS_PATH, MIN_SUPPORT
    from .data_loader import basket_to_transactions, build_basket

    parser = argparse.ArgumentParser(description="Dựng FP-Tree")
    parser.add_argument("--real", action="store_true", help="dựng cây trên dữ liệu thật (tốn thời gian và RAM)")
    parser.add_argument("--min-support", type=float, default=MIN_SUPPORT,
                        help="chỉ giữ item có support >= giá trị này (0 = toàn bộ 2,485 item)")
    args = parser.parse_args()

    toy_check()
    print("\nVí dụ tính tay: OK")

    if args.real:
        basket, _ = build_basket(FACT_MOVIE_RATINGS_PATH)
        transactions = basket_to_transactions(basket)
        t0 = time.perf_counter()
        tree = FPTree(transactions, args.min_support)
        print(f"\nDựng cây (min_support={args.min_support}) mất {time.perf_counter() - t0:.1f} giây")
        print(tree.stats())
        print(tree.header.head(10))
