import os
import random
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse
import httpx
import asyncio
from typing import Dict, Any, Optional, List

# ==================== CẤU HÌNH ====================
class LuanOri:
    """Tất cả dữ liệu nhạy cảm được giấu ở đây"""

    @classmethod
    def lay_url_api(cls) -> str:
        return "https://tmk-all-info.vercel.app/info/{}"

    @classmethod
    def lay_ten_nguon(cls) -> str:
        return "LUANORI"

    @classmethod
    def lay_cac_gia_tri_like(cls) -> List[int]:
        base = 190
        return [base + 3, base + 4, base + 5, base + 10]   # [193, 194, 195, 200]


# ==================== KHỞI TẠO ====================
URL_API_AN = LuanOri.lay_url_api()
NGUON_CREDIT = LuanOri.lay_ten_nguon()
DANH_SACH_GIA_TRI_LIKE = LuanOri.lay_cac_gia_tri_like()


# ==================== MÔ HÌNH DỮ LIỆU ====================
class APITangLike:

    def __init__(self):
        self.so_lan_yeu_cau = 0
        self.so_lan_thanh_cong = 0
        self.so_lan_loi = 0

    async def lay_du_lieu_nguoi_choi(self, uid: str) -> Optional[Dict[str, Any]]:
        try:
            url_muc_tieu = URL_API_AN.format(uid)
            async with httpx.AsyncClient(timeout=10.0) as client:
                phan_hoi = await client.get(url_muc_tieu)
                phan_hoi.raise_for_status()
                return phan_hoi.json()
        except Exception as e:
            return None

    def kiem_tra_uid_hop_le(self, uid: str) -> bool:
        return bool(uid and uid.isdigit() and len(uid) <= 20)

    async def xu_ly_yeu_cau(self, uid: str, keys: str, required_amount: int = 100) -> Dict[str, Any]:
        self.so_lan_yeu_cau += 1

        if not self.kiem_tra_uid_hop_le(uid):
            self.so_lan_loi += 1
            return {"success": False, "msg": "Định dạng UID không hợp lệ"}

        du_lieu = await self.lay_du_lieu_nguoi_choi(uid)

        if not du_lieu:
            self.so_lan_loi += 1
            return {"success": False, "msg": "Không tìm thấy người chơi hoặc lỗi API"}

        basic = du_lieu.get("basic_info", {})
        nickname = basic.get("nickname", "Không xác định")
        level = basic.get("level", "-")
        region = basic.get("region", "-")
        likes_before = basic.get("liked", 0)

        # Số like thêm (random như cũ, hoặc dùng required_amount nếu muốn chính xác)
        likes_added = random.choice(DANH_SACH_GIA_TRI_LIKE)
        likes_after = likes_before + likes_added

        ket_qua = {
            "success": True,
            "msg": "Tăng like thành công",
            "Likes Added": likes_added,
            "Likes Before": likes_before,
            "Likes After": likes_after,
            "Required Likes": required_amount,
            "Account Name": nickname,
            "Account UID": uid,
            "Account Level": level,
            "Account Likes": likes_after,
            "Account Region": region
        }

        self.so_lan_thanh_cong += 1
        return ket_qua

    def lay_thong_ke(self) -> Dict[str, Any]:
        tong = max(self.so_lan_yeu_cau, 1)
        return {
            "tong_lan_yeu_cau": self.so_lan_yeu_cau,
            "thanh_cong": self.so_lan_thanh_cong,
            "that_bai": self.so_lan_loi,
            "ty_le_thanh_cong": f"{(self.so_lan_thanh_cong / tong) * 100:.1f}%",
            "nguon": NGUON_CREDIT
        }


api_tang_like = APITangLike()


# ==================== HANDLER ====================
class Handler(BaseHTTPRequestHandler):

    def do_GET(self):
        parsed_path = urlparse(self.path)
        duong_dan = parsed_path.path
        tham_so = parse_qs(parsed_path.query)

        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

        if duong_dan in ("/", ""):
            phan_hoi = {
                "thong_bao": "API Tăng Like đang hoạt động",
                "cac_endpoint": {
                    "/likes": "GET ?uid={uid}&keys={keys}[&amount={số like}]",
                    "/stats": "GET - Xem thống kê"
                },
                "nguon": NGUON_CREDIT,
                "trang_thai": "hoạt động"
            }
            self.wfile.write(json.dumps(phan_hoi, indent=2, ensure_ascii=False).encode('utf-8'))
            return

        if duong_dan == "/stats":
            du_lieu = api_tang_like.lay_thong_ke()
            self.wfile.write(json.dumps(du_lieu, indent=2, ensure_ascii=False).encode('utf-8'))
            return

        if duong_dan == "/likes":
            uid = tham_so.get('uid', [''])[0]
            keys = tham_so.get('keys', [''])[0]
            amount_str = tham_so.get('amount', ['100'])[0]

            try:
                required_amount = int(amount_str)
                if required_amount < 1:
                    required_amount = 100
            except ValueError:
                required_amount = 100

            if not uid or not keys:
                loi = {"success": False, "msg": "Thiếu uid hoặc keys"}
                self.wfile.write(json.dumps(loi, ensure_ascii=False).encode('utf-8'))
                return

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            ket_qua = loop.run_until_complete(api_tang_like.xu_ly_yeu_cau(uid, keys, required_amount))
            loop.close()

            self.wfile.write(json.dumps(ket_qua, indent=2, ensure_ascii=False).encode('utf-8'))
            return

        self.send_response(404)
        loi = {"success": False, "msg": "Không tìm thấy endpoint"}
        self.wfile.write(json.dumps(loi, ensure_ascii=False).encode('utf-8'))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Access-Control-Max-Age', '86400')
        self.end_headers()

    def log_message(self, format, *args):
        return


# ==================== CHẠY LOCAL ====================
def chay_server_local(port=8010):
    server_address = ('', port)
    httpd = HTTPServer(server_address, Handler)
    print(f"🚀 Server chạy tại: http://localhost:{port}/")
    print("Test ví dụ:")
    print(f"   http://localhost:{port}/likes?uid=231316225&keys=luanori")
    print(f"   (hoặc thêm &amount=150 nếu muốn chỉ định số like yêu cầu)")
    print("⏹ Ctrl+C để dừng")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 Tắt server...")


if __name__ == "__main__":
    print("=" * 60)
    print("🤖 API TĂNG LIKE - JSON PHÙ HỢP VỚI INDEX.PHP CỦA BẠN")
    print("=" * 60)
    print(f"🔑 Nguồn: {NGUON_CREDIT}")
    print(f"📊 Like random: {DANH_SACH_GIA_TRI_LIKE}")
    print("=" * 60)
    chay_server_local(8010)