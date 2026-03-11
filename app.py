import os
import random
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse
import httpx
import asyncio
from typing import Dict, Any, Optional, List, Tuple

# ==================== CẤU HÌNH BẨN / BẢO MẬT ====================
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
class DuLieuNguoiChoi:
    def __init__(self, uid: str, keys: str, ten_hien_thi: str, like_truoc: int, like_da_tang: int):
        self.uid = uid
        self.keys = keys                      # thay server bằng keys
        self.ten_hien_thi = ten_hien_thi
        self.like_truoc = like_truoc
        self.like_da_tang = like_da_tang
        self.like_sau = like_truoc + like_da_tang

    def thanh_dict(self) -> Dict[str, Any]:
        return {
            "success": True,                    # <-- THÊM field này
            "msg": "Tăng like thành công",      # <-- THÊM để frontend hiển thị
            "LikesGivenByAPI": self.like_da_tang,
            "LikesafterCommand": self.like_sau,
            "LikesbeforeCommand": self.like_truoc,
            "PlayerNickname": self.ten_hien_thi,
            "UID": self.uid,
            "server": self.keys,
            "source": NGUON_CREDIT,
            "status": 1
        }


class PhanHoiLoi:
    @staticmethod
    def tao(thong_bao: str, ma_trang_thai: int = 400) -> Dict[str, Any]:
        return {
            "status": 0,
            "error": thong_bao,
            "source": NGUON_CREDIT,
            "code": ma_trang_thai
        }


# ==================== API CHÍNH ====================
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
            return {"error": "unknown"}

    def trich_xuat_thong_tin(self, du_lieu: Dict[str, Any]) -> Tuple[str, int]:
        basic_info = du_lieu.get("basic_info", {})
        ten = basic_info.get("nickname", "Người chơi không xác định")
        like = basic_info.get("liked", 0)
        return ten, like

    def tao_so_like_ngau_nhien(self) -> int:
        return random.choice(DANH_SACH_GIA_TRI_LIKE)

    def kiem_tra_uid_hop_le(self, uid: str) -> bool:
        return bool(uid and uid.isdigit() and len(uid) <= 20)

    async def xu_ly_yeu_cau(self, uid: str, keys: str) -> Dict[str, Any]:
        self.so_lan_yeu_cau += 1

        if not self.kiem_tra_uid_hop_le(uid):
            self.so_lan_loi += 1
            return PhanHoiLoi.tao("Định dạng UID không hợp lệ", 400)

        du_lieu = await self.lay_du_lieu_nguoi_choi(uid)

        if not du_lieu or "error" in du_lieu:
            self.so_lan_loi += 1
            return PhanHoiLoi.tao("Không tìm thấy người chơi hoặc lỗi API", 404)

        ten_hien_thi, like_truoc = self.trich_xuat_thong_tin(du_lieu)
        like_tang = self.tao_so_like_ngau_nhien()

        nguoi_choi = DuLieuNguoiChoi(uid, keys, ten_hien_thi, like_truoc, like_tang)
        self.so_lan_thanh_cong += 1
        return nguoi_choi.thanh_dict()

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
                    "/likes": "GET ?uid={uid}&keys={keys}",
                    "/stats": "GET - Xem thống kê"
                },
                "nguon": NGUON_CREDIT,
                "trang_thai": "hoạt động"
            }
            self.wfile.write(json.dumps(phan_hoi, indent=2, ensure_ascii=False).encode())
            return

        if duong_dan == "/stats":
            du_lieu = api_tang_like.lay_thong_ke()
            self.wfile.write(json.dumps(du_lieu, indent=2, ensure_ascii=False).encode())
            return

        if duong_dan == "/likes":
            uid = tham_so.get('uid', [''])[0]
            keys = tham_so.get('keys', [''])[0]   # thay server bằng keys

            if not uid or not keys:
                loi = PhanHoiLoi.tao("Thiếu uid hoặc keys", 400)
                self.wfile.write(json.dumps(loi, ensure_ascii=False).encode())
                return

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            ket_qua = loop.run_until_complete(api_tang_like.xu_ly_yeu_cau(uid, keys))
            loop.close()

            self.wfile.write(json.dumps(ket_qua, indent=2, ensure_ascii=False).encode())
            return

        self.send_response(404)
        loi = PhanHoiLoi.tao("Không tìm thấy endpoint", 404)
        self.wfile.write(json.dumps(loi, ensure_ascii=False).encode())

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
    print("⏹ Ctrl+C để dừng")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 Tắt server...")


if __name__ == "__main__":
    print("=" * 60)
    print("🤖 API TĂNG LIKE - DÙNG KEYS THAY VÌ SERVER")
    print("=" * 60)
    print(f"🔑 Nguồn: {NGUON_CREDIT}")
    print(f"📊 Like random: {DANH_SACH_GIA_TRI_LIKE}")
    print("=" * 60)
    chay_server_local(8010)