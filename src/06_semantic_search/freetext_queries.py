# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/freetext_queries.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Bộ 30 truy vấn mô tả cốt truyện song ngữ Anh-Việt viết tay (tránh từ
#            trong tên phim) dùng đánh giá tìm kiếm known-item và thiên lệch tiêu đề.
# ==============================================================================

"""Hand-written free-text benchmark for P06 (known-item search).

Each entry describes one well-known film *without* using any word from its
title, once in English and once in Vietnamese. A query is answered correctly
when the described film appears in the Top-K. Because every query avoids the
title, the set also exposes title-word bias: a model that matches title words
instead of plot meaning ranks unrelated films with similar names first.
"""

from __future__ import annotations

# (title, release_year, english_query, vietnamese_query)
FREETEXT_QUERIES: list[tuple[str, int, str, str]] = [
    (
        "Memento", 2000,
        "a man who cannot form new memories uses tattoos and polaroid photos to track down his wife's killer",
        "người đàn ông mất trí nhớ ngắn hạn dùng hình xăm và ảnh polaroid để truy tìm kẻ đã giết vợ mình",
    ),
    (
        "Inception", 2010,
        "a thief who steals secrets by entering people's dreams is hired to plant an idea in a target's mind",
        "kẻ trộm bí mật bằng cách xâm nhập giấc mơ được thuê để cấy một ý tưởng vào đầu mục tiêu",
    ),
    (
        "Interstellar", 2014,
        "astronauts travel through a wormhole near Saturn to find a new home for humanity as Earth dies",
        "các phi hành gia du hành qua lỗ sâu gần sao Thổ để tìm hành tinh mới cho loài người khi Trái Đất đang chết dần",
    ),
    (
        "The Matrix", 1999,
        "a hacker learns that reality is a computer simulation controlled by machines and joins a rebellion",
        "một hacker phát hiện thế giới thực chỉ là mô phỏng máy tính do máy móc điều khiển và gia nhập cuộc nổi dậy",
    ),
    (
        "Titanic", 1997,
        "a poor artist and a rich young woman fall in love aboard a luxury ship that sinks after hitting an iceberg",
        "chàng họa sĩ nghèo và cô gái giàu có yêu nhau trên con tàu sang trọng bị chìm sau khi đâm phải tảng băng trôi",
    ),
    (
        "Jurassic Park", 1993,
        "scientists clone dinosaurs for an island tourist attraction and the animals escape",
        "các nhà khoa học nhân bản khủng long cho công viên giải trí trên đảo và chúng thoát ra ngoài",
    ),
    (
        "Finding Nemo", 2003,
        "a clownfish father crosses the ocean to rescue his son captured by a diver",
        "cá hề bố vượt đại dương để giải cứu con trai bị thợ lặn bắt đi",
    ),
    (
        "WALL·E", 2008,
        "a small trash-compacting robot left alone on an abandoned Earth falls in love with a sleek probe robot",
        "chú robot dọn rác cô đơn trên Trái Đất bỏ hoang phải lòng một robot thăm dò",
    ),
    (
        "Toy Story", 1995,
        "a cowboy doll feels threatened when a new space ranger action figure becomes the favorite plaything",
        "chú búp bê cao bồi cảm thấy bị đe dọa khi món đồ chơi phi hành gia mới trở thành món được yêu thích nhất",
    ),
    (
        "The Godfather", 1972,
        "the aging patriarch of an organized crime dynasty transfers control to his reluctant youngest son",
        "ông trùm già của gia đình mafia chuyển giao quyền lực cho cậu con trai út vốn không muốn dính líu",
    ),
    (
        "Jaws", 1975,
        "a police chief, a marine biologist and a fisherman hunt a great white shark terrorizing a beach town",
        "cảnh sát trưởng, nhà sinh vật biển và ngư dân săn con cá mập trắng khổng lồ đang khủng bố thị trấn ven biển",
    ),
    (
        "The Shawshank Redemption", 1994,
        "a banker wrongly convicted of murder befriends a fellow inmate and plans his escape over decades in prison",
        "chủ ngân hàng bị kết án oan tội giết người kết bạn với một bạn tù và âm thầm lên kế hoạch vượt ngục suốt nhiều năm",
    ),
    (
        "Back to the Future", 1985,
        "a teenager accidentally travels thirty years into the past in a time machine car built by an eccentric scientist",
        "cậu thiếu niên vô tình quay ngược thời gian ba mươi năm bằng chiếc xe cỗ máy thời gian do nhà khoa học lập dị chế tạo",
    ),
    (
        "The Lion King", 1994,
        "a young prince flees his realm after his father's death and must return to reclaim the throne from his uncle",
        "chú sư tử con bỏ trốn khỏi vương quốc sau cái chết của cha và phải trở về giành lại ngôi vua từ tay người chú",
    ),
    (
        "Gravity", 2013,
        "two astronauts are stranded in orbit after debris destroys their space shuttle",
        "hai phi hành gia mắc kẹt ngoài quỹ đạo sau khi mảnh vỡ phá hủy tàu con thoi của họ",
    ),
    (
        "The Martian", 2015,
        "an astronaut left behind on the red planet must grow food and survive until rescue",
        "phi hành gia bị bỏ lại trên hành tinh đỏ phải tự trồng thức ăn để sống sót chờ giải cứu",
    ),
    (
        "Up", 2009,
        "an elderly widower ties thousands of balloons to his house and flies to South America with a young scout",
        "ông lão góa vợ buộc hàng nghìn quả bóng bay vào ngôi nhà và bay tới Nam Mỹ cùng một cậu bé hướng đạo sinh",
    ),
    (
        "Parasite", 2019,
        "a poor family schemes to become employed by a wealthy household by posing as unrelated skilled workers",
        "gia đình nghèo lần lượt lừa để được làm thuê cho một gia đình giàu có bằng cách giả làm người lạ có tay nghề",
    ),
    (
        "Get Out", 2017,
        "a young Black man visits his white girlfriend's family estate and uncovers a disturbing secret",
        "chàng trai da đen về thăm nhà bạn gái da trắng và phát hiện bí mật kinh hoàng của gia đình cô",
    ),
    (
        "Mad Max: Fury Road", 2015,
        "in a desert wasteland a woman rebels against a tyrant and flees in a war rig with his captive wives",
        "giữa sa mạc hoang tàn, một nữ chiến binh nổi dậy chống bạo chúa và chở những người vợ bị giam cầm của hắn bỏ trốn",
    ),
    (
        "Frozen", 2013,
        "a princess with icy powers accidentally traps her kingdom in eternal winter and her sister sets out to find her",
        "nàng công chúa có phép băng giá vô tình khiến vương quốc chìm trong mùa đông vĩnh cửu và em gái cô lên đường tìm chị",
    ),
    (
        "Ratatouille", 2007,
        "a rat with a refined sense of taste dreams of becoming a chef in a Paris restaurant",
        "chú chuột có vị giác tinh tế mơ ước trở thành đầu bếp tại một nhà hàng ở Paris",
    ),
    (
        "The Truman Show", 1998,
        "a man discovers his entire life has been a television program broadcast to the world",
        "người đàn ông phát hiện cả cuộc đời mình là một chương trình truyền hình phát sóng cho cả thế giới",
    ),
    (
        "Groundhog Day", 1993,
        "a cynical weatherman is forced to relive the same twenty-four hours over and over in a small town",
        "anh phóng viên thời tiết cay độc bị mắc kẹt sống đi sống lại cùng một ngày ở thị trấn nhỏ",
    ),
    (
        "Home Alone", 1990,
        "a boy accidentally left behind when his family flies away for Christmas defends his house from two burglars",
        "cậu bé bị bỏ quên khi cả gia đình đi nghỉ Giáng sinh và phải một mình chống lại hai tên trộm",
    ),
    (
        "Spirited Away", 2001,
        "a girl trapped in a world of spirits works at a bathhouse to free her parents who were turned into pigs",
        "cô bé lạc vào thế giới linh hồn phải làm việc trong nhà tắm để cứu cha mẹ bị biến thành lợn",
    ),
    (
        "The Silence of the Lambs", 1991,
        "a young FBI trainee seeks help from an imprisoned cannibal psychiatrist to catch a serial killer",
        "nữ học viên FBI nhờ một bác sĩ tâm thần ăn thịt người đang bị giam giúp truy bắt kẻ giết người hàng loạt",
    ),
    (
        "Gladiator", 2000,
        "a betrayed Roman general is sold into slavery and fights in the arena to avenge his family",
        "vị tướng La Mã bị phản bội bị bán làm nô lệ và chiến đấu trên đấu trường để trả thù cho gia đình",
    ),
    (
        "Forrest Gump", 1994,
        "a kind man with a low IQ unwittingly takes part in major moments of American history while loving his childhood friend",
        "người đàn ông hiền lành chỉ số IQ thấp vô tình góp mặt trong nhiều sự kiện lịch sử nước Mỹ mà vẫn yêu người bạn thời thơ ấu",
    ),
    (
        "Avatar", 2009,
        "a paraplegic marine controls an alien body on the moon Pandora and sides with the natives against a mining company",
        "người lính thủy quân lục chiến bị liệt điều khiển cơ thể người ngoài hành tinh trên mặt trăng Pandora và đứng về phía thổ dân chống lại tập đoàn khai khoáng",
    ),
]
