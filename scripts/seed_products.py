import random
from src.core.database import db_session
from src.models import Product

PRODUCT_TEMPLATES = [
    ("Kem dưỡng da mặt Retinol", "https://shopee.vn/product/retinol-cream"),
    ("Serum vitamin C làm sáng da", "https://shopee.vn/product/vitamin-c-serum"),
    ("Toner cân bằng da chiết xuất trà xanh", "https://shopee.vn/product/green-tea-toner"),
    ("Kem chống nắng SPF50 PA+++", "https://shopee.vn/product/sunscreen-spf50"),
    ("Sữa rửa mặt tạo bọt dịu nhẹ", "https://shopee.vn/product/gentle-cleanser"),
    ("Mặt nạ đất sét kiểm soát dầu", "https://shopee.vn/product/clay-mask"),
    ("Tinh chất dưỡng ẩm Hyaluronic Acid", "https://shopee.vn/product/ha-essence"),
    ("Kem mắt giảm quầng thâm", "https://shopee.vn/product/eye-cream"),
    ("Nước tẩy trang dạng dầu", "https://shopee.vn/product/cleansing-oil"),
    ("Xịt khoáng dưỡng ẩm Thermal Water", "https://shopee.vn/product/thermal-mist"),
    ("Son dưỡng môi SPF15", "https://shopee.vn/product/lip-balm-spf"),
    ("Gel rửa mặt cho da dầu mụn", "https://shopee.vn/product/acne-gel-cleanser"),
    ("Niacinamide 10% serum thu nhỏ lỗ chân lông", "https://shopee.vn/product/niacinamide-serum"),
    ("Kem dưỡng thể dưỡng ẩm sâu", "https://shopee.vn/product/body-lotion"),
    ("Dầu gội trị gàu chiết xuất bạc hà", "https://shopee.vn/product/anti-dandruff-shampoo"),
    ("Dầu xả phục hồi tóc hư tổn", "https://shopee.vn/product/repair-conditioner"),
    ("Mặt nạ ủ tóc collagen", "https://shopee.vn/product/collagen-hair-mask"),
    ("Xịt dưỡng tóc không cần xả", "https://shopee.vn/product/leave-in-spray"),
    ("Tinh dầu dưỡng tóc argan", "https://shopee.vn/product/argan-hair-oil"),
    ("Kem ủ tóc phục hồi keratin", "https://shopee.vn/product/keratin-treatment"),
    ("Son lì lâu trôi 24h", "https://shopee.vn/product/matte-lipstick-24h"),
    ("Phấn phủ kiểm soát dầu mịn da", "https://shopee.vn/product/oil-control-powder"),
    ("Kem nền che khuyết điểm full coverage", "https://shopee.vn/product/foundation-fullcoverage"),
    ("Mascara cong mi dài lâu trôi", "https://shopee.vn/product/curling-mascara"),
    ("Kẻ mắt nước không lem", "https://shopee.vn/product/waterproof-eyeliner"),
    ("Phấn mắt 12 màu tone earth", "https://shopee.vn/product/eyeshadow-palette-earth"),
    ("Má hồng dạng phấn tone cam đào", "https://shopee.vn/product/blush-peach"),
    ("Kem che khuyết điểm dạng lỏng", "https://shopee.vn/product/liquid-concealer"),
    ("Highlight dạng phấn glow tự nhiên", "https://shopee.vn/product/powder-highlighter"),
    ("Xịt khóa nền lâu trôi", "https://shopee.vn/product/setting-spray"),
    ("Thực phẩm bổ sung collagen dạng bột", "https://shopee.vn/product/collagen-powder"),
    ("Viên uống trắng da glutathione", "https://shopee.vn/product/glutathione-pills"),
    ("Vitamin C 1000mg tăng đề kháng", "https://shopee.vn/product/vitamin-c-1000mg"),
    ("Thực phẩm bổ sung biotin cho tóc móng", "https://shopee.vn/product/biotin-supplement"),
    ("Trà giảm cân detox thảo mộc", "https://shopee.vn/product/detox-slimming-tea"),
    ("Nước uống collagen peptide nhật bản", "https://shopee.vn/product/collagen-drink-jp"),
    ("Gel trị mụn Benzoyl Peroxide 2.5%", "https://shopee.vn/product/bp-acne-gel"),
    ("Tẩy da chết vật lý chiết xuất mơ", "https://shopee.vn/product/apricot-scrub"),
    ("Kem dưỡng trắng da toàn thân", "https://shopee.vn/product/whitening-body-cream"),
    ("Dầu dừa nguyên chất đa năng", "https://shopee.vn/product/virgin-coconut-oil"),
    ("Xịt chống muỗi thảo dược", "https://shopee.vn/product/herbal-mosquito-spray"),
    ("Nước hoa hồng cân bằng da Rose Water", "https://shopee.vn/product/rose-water-toner"),
    ("Kem trị thâm nách dưỡng trắng", "https://shopee.vn/product/underarm-whitening"),
    ("Miếng dán mụn đầu đen mũi", "https://shopee.vn/product/blackhead-nose-strip"),
    ("Bông tẩy trang siêu mềm không xơ", "https://shopee.vn/product/cotton-pads"),
    ("Cây lăn khử mùi không bít lỗ chân lông", "https://shopee.vn/product/deodorant-roll"),
    ("Kem tẩy lông chiết xuất aloe vera", "https://shopee.vn/product/hair-removal-cream"),
    ("Sữa dưỡng thể trắng da niacinamide", "https://shopee.vn/product/whitening-body-milk"),
    ("Dầu massage thư giãn lavender", "https://shopee.vn/product/lavender-massage-oil"),
    ("Mặt nạ giấy dưỡng ẩm hàng ngày", "https://shopee.vn/product/daily-sheet-mask"),
]


def seed_products():
    with db_session() as db:
        for i, (name, url) in enumerate(PRODUCT_TEMPLATES):
            product = Product(
                name=name,
                price=random.randint(50_000, 800_000),
                commission_rate=round(random.uniform(0.05, 0.20), 2),
                sold_count=random.randint(100, 50_000),
                product_url=f"{url}-{i+1}",
            )
            db.add(product)
        db.commit()
        print(f"Seeded {len(PRODUCT_TEMPLATES)} products.")


if __name__ == "__main__":
    seed_products()
