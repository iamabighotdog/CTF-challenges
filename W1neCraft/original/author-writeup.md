# W1neCraft

Nhìn bên ngoài đây chỉ là một server Minecraft nhỏ: có một người chơi tên W1_player, có 1 plugin liên quan tới chall và có một plugin anti-cheat trông khá nghiêm túc. Thực tế, bài có hai hướng giải. Hướng đầu dựa 1 kỹ thuật cũ(Randar) để lần theo vị trí của W1_player; hướng còn lại là leo quyền qua UI của anti-cheat.

## Hướng 1: Lần theo W1_player bằng Randar

Khi gõ /start, server đưa người chơi về spawn rồi chọn một Woodland Mansion. W1_player được chuyển tới khu vực mansion đó và ta sẽ không biết mansion nào được chọn, nhưng world generation của server vẫn là Minecraft 1.12.2 vanilla. Đây là phần Randar có thể lợi dụng.

Đầu tiên, vào server bằng client Forge 1.12.2 có ReplayMod và bật record. Sau khi bắt đầu challenge, đi quanh spawn để load chunk mới rồi đào liên tục vài block. Mục tiêu là tạo ra các item drop bình thường trong lúc client đang nhận dữ liệu chunk.
Sau khi đã có một đoạn replay đủ dài, dừng record rồi mở [Hobune Randar](https://hobune.stream/randar/). Kéo file .mcpr vào trang này để tool xử lý. Một replay sẽ có dòng dạng: Located someone between [24907392, 12936832] and [24908671, 12938111]

Đây là vùng chứa người chơi mà Randar suy ra được, chứ không phải tọa độ chính xác của W1_player vì vậy chúng ta cần phải lấy seed/region mà Randar khôi phục được, mở Chunkbase hoặc structure viewer để tìm các mansion trong vùng đó. Mansion nào nằm trong vùng Randar trả về chính là tọa độ cần tìm.

Sau khi có tọa độ mansion, dùng: /w1tp <x> <z> và khi tới được vị trí của W1_player server sẽ tự trả ra flag.

## Hướng 2: Dùng anticheat để leo OP hoặc RCE

Attachment có w1anticheat.jar. Nếu chỉ nhìn command thì /w1ac có vẻ an toàn, vì lệnh này yêu cầu permission level 4, tức chỉ OP mới dùng được. Tuy nhiên phần xử lý click trong inventory lại không kiểm tra chặt, SessionRegistry.reviewTransaction() bắt packet click chuột của người chơi nhưng nó chỉ hỏi chest hiện tại có title giống một menu của anti-cheat hay không. Nó không kiểm tra chest đó có phải GUI do /w1ac tạo ra, cũng không đối chiếu window id và phần còn lại cũng chỉ kiểm tra thêm tên custom và loại item trong chest. Vì thế một chest thường được đổi tên(đổi bằng anvil) cũng có thể giả làm menu admin để RCE.

Có rất nhiều để bypass truy cập vào menu của AntiCheat, đây cũng là 1 cách để ví dụ:
Đặt một chest rồi rename thành W1 AntiCheat. Trong chest đó, đặt một chest item được rename là Manage Checks và click vào item. Server sẽ nhận nhầm đây là nút trong UI thật(UI W1 AntiCheat), sau đó tự mở danh sách các check.
Từ đây đi theo menu Manage Checks -> Speed -> Punishment Commands -> Add Punishment Command. Game sẽ yêu cầu nhập một punishment command. Nhập lệnh sau: /tp tencuaban W1_player

Tiếp theo trigger Speed check của Anticheat bằng cách bật speedhack để bị thực hiện punishment commands trên bản thân. Và chúng ta sẽ được teleport tới W1_player và nhận được flag :VVVVV.