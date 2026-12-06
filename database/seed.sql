-- ==============================================================================
-- database/seed.sql
-- Initial seed data for MyCíne (MySQL): Taxonomy, Demo User, and Sample Movie
-- ==============================================================================

-- 1. Genres (Aligned with lib/taxonomy.ts)
INSERT IGNORE INTO genres (id, name, slug, description) VALUES
(UUID(), 'Hành Động', 'hanh-dong', 'Những pha rượt đuổi ngoạn mục và chiến đấu nghẹt thở'),
(UUID(), 'Tình Cảm', 'tinh-cam', 'Những câu chuyện tình yêu ngọt ngào và lay động lòng người'),
(UUID(), 'Hài Hước', 'phim-hai', 'Tiếng cười sảng khoái cùng những tình huống dí dỏm'),
(UUID(), 'Cổ Trang', 'co-trang', 'Những trang sử hào hùng và thế giới kiếm hiệp kỳ ảo'),
(UUID(), 'Tâm Lý', 'tam-ly', 'Đi sâu vào nội tâm con người và những góc khuất xã hội'),
(UUID(), 'Kinh Dị', 'kinh-di', 'Trải nghiệm cảm giác rùng rợn và hồi hộp đến thót tim'),
(UUID(), 'Hình Sự', 'hinh-su', 'Phá án căng thẳng, đấu trí giữa cảnh sát và tội phạm'),
(UUID(), 'Khoa Học Viễn Tưởng', 'khoa-hoc-vien-tuong', 'Khám phá vũ trụ, tương lai và công nghệ đột phá'),
(UUID(), 'Chính Kịch', 'chinh-kich', 'Các tác phẩm điện ảnh sâu lắng, giàu tính nhân văn'),
(UUID(), 'Phiêu Lưu', 'phieu-luu', 'Những chuyến thám hiểm kỳ thú đến những vùng đất mới'),
(UUID(), 'Hoạt Hình', 'hoat-hinh', 'Thế giới hoạt hoạ rực rỡ sắc màu cho mọi lứa tuổi'),
(UUID(), 'Gây Cấn', 'gay-can', 'Nhịp phim dồn dập với những cú lật tẩy bất ngờ'),
(UUID(), 'Bí Ẩn', 'bi-an', 'Những bí mật ẩn giấu chờ lời giải đáp'),
(UUID(), 'Gia Đình', 'gia-dinh', 'Tình cảm gia đình thiêng liêng và ấm áp tình thân'),
(UUID(), 'Chiến Tranh', 'chien-tranh', 'Tái hiện sự khốc liệt và tinh thần bất khuất của người lính'),
(UUID(), 'Tài Liệu', 'tai-lieu', 'Những câu chuyện chân thực về cuộc sống và thiên nhiên');

-- 2. Countries (Aligned with lib/taxonomy.ts)
INSERT IGNORE INTO countries (id, name, slug, description) VALUES
(UUID(), 'Trung Quốc', 'trung-quoc', 'Phim truyền hình và điện ảnh Hoa Ngữ'),
(UUID(), 'Hàn Quốc', 'han-quoc', 'K-Drama lãng mạn và điện ảnh Hàn Quốc đỉnh cao'),
(UUID(), 'Âu Mỹ', 'au-my', 'Bom tấn Hollywood và series đỉnh cao phương Tây'),
(UUID(), 'Nhật Bản', 'nhat-ban', 'Anime, live-action và điện ảnh xứ sở hoa anh đào'),
(UUID(), 'Thái Lan', 'thai-lan', 'Phim truyền hình T-Drama và phim kinh dị đặc sắc'),
(UUID(), 'Việt Nam', 'viet-nam', 'Điện ảnh Việt Nam với các tác phẩm đậm chất quê hương'),
(UUID(), 'Hồng Kông', 'hong-kong', 'Phim TVB kinh điển, võ thuật và hành động đỉnh cao'),
(UUID(), 'Đài Loan', 'dai-loan', 'Phim thần tượng và tâm lý xã hội sâu sắc'),
(UUID(), 'Anh Quốc', 'anh', 'Phim cổ điển và truyền hình Anh Quốc chuẩn mực'),
(UUID(), 'Pháp', 'phap', 'Điện ảnh nghệ thuật Pháp lãng mạn và tinh tế'),
(UUID(), 'Ấn Độ', 'an-do', 'Phim Bollywood hoành tráng, âm nhạc và cảm xúc');

-- 3. Demo User & Admin User
--    demo@mycine.com  (password: demo123456,  role: user)
--    admin@mycine.com (password: admin123456, role: admin)
INSERT INTO users (id, email, username, password_hash, role) VALUES
('a0000000-0000-0000-0000-000000000001', 'demo@mycine.com', 'demo_user', 'scrypt$7afd3818e3460365baeb7196bbc27181$146920019dc8c202dadea5bfba89003b73aae0a0145b4777b4c533b1febbc3457ce665469c6900e97ec95c98a4400a05b76625a4978cac53c34c2a2e57b728f3', 'user'),
('a0000000-0000-0000-0000-000000000002', 'admin@mycine.com', 'admin', 'scrypt$ae27a79506cdaf5c947e2b64413a0d2b$c4ccc6cb273d9c25406eb58172d5caf5a0e2cbcc8da969bb2522fc741871523a7f01a211ba1f29c2ad2cc51e65b9028525af444740a8de980258b926cad36d8b', 'admin')
ON DUPLICATE KEY UPDATE
    role = VALUES(role),
    password_hash = IF(password_hash LIKE '$2%', VALUES(password_hash), password_hash);

-- 4. Sample Movie Cache Demo
INSERT IGNORE INTO movies (
    id, slug, name, original_name, description, thumb_url, poster_url,
    year, total_episodes, current_episode, duration, quality, language,
    director, casts, source, metadata_status, cast_data
) VALUES (
    'b0000000-0000-0000-0000-000000000001',
    'mai-2024',
    'Mai',
    'Mai (2024)',
    'Một câu chuyện tình cảm sâu sắc về cuộc sống, tình yêu và những lựa chọn của người phụ nữ.',
    'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba',
    'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba',
    2024,
    1,
    'Full HD',
    '131 phút',
    'FHD',
    'Vietsub',
    'Trấn Thành',
    'Phương Anh Đào, Tuấn Trần, Trấn Thành, Uyển Ân',
    'nguonc',
    'ready',
    '[]'
);

SET @mai_movie_id = (SELECT id FROM movies WHERE slug = 'mai-2024' LIMIT 1);

-- Relate sample movie with Vietnam country and Tâm Lý / Tình Cảm genres
INSERT IGNORE INTO movie_countries (movie_id, country_id)
SELECT @mai_movie_id, id FROM countries WHERE slug = 'viet-nam' AND @mai_movie_id IS NOT NULL;

INSERT IGNORE INTO movie_genres (movie_id, genre_id)
SELECT @mai_movie_id, id FROM genres WHERE slug IN ('tam-ly', 'tinh-cam') AND @mai_movie_id IS NOT NULL;

-- Server and Episode
INSERT IGNORE INTO servers (id, movie_id, server_name)
SELECT 'c0000000-0000-0000-0000-000000000001', @mai_movie_id, 'Vietsub #1'
FROM DUAL WHERE @mai_movie_id IS NOT NULL;

SET @mai_server_id = (
    SELECT id FROM servers
    WHERE movie_id = @mai_movie_id AND server_name = 'Vietsub #1'
    LIMIT 1
);

INSERT IGNORE INTO episodes (id, movie_id, server_id, name, slug, embed_url, episode_number)
SELECT
    'd0000000-0000-0000-0000-000000000001',
    @mai_movie_id,
    @mai_server_id,
    'Tập Full',
    'tap-full',
    'https://player.phimapi.com/player/?url=https://example.com/mai-2024.m3u8',
    1
FROM DUAL WHERE @mai_movie_id IS NOT NULL AND @mai_server_id IS NOT NULL;
