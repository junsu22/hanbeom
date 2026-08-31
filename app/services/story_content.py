"""오늘의 K-스토리 & 운세 — 정적 콘텐츠.

설화/위인 이야기와 운세 문구는 매번 LLM을 호출하지 않고 고정된 데이터에서
꺼내 쓴다. 여러 사용자가 동시에 봐도 같은 이야기를 봐야 하고(사실 검증 불필요한
저위험 콘텐츠), 운세 역시 재미용이라 굳이 API 비용을 들일 필요가 없다.
"""

import hashlib
from datetime import date

# 캐노니컬 키 → 카드 데이터. order는 목록 정렬 순서, free=True는 항상 잠금 해제된
# 스타터 카드(대기/해금 로직 없이 누구나 바로 읽을 수 있음).
STORIES: dict[str, dict] = {
    "sun_moon_siblings": {
        "order": 0,
        "free": True,
        "category": "folktale",
        "title": {
            "ko": "해와 달이 된 오누이", "en": "The Sun and Moon Siblings",
            "ja": "太陽と月になった兄妹", "zh": "变成太阳和月亮的兄妹",
            "th": "พี่น้องผู้กลายเป็นดวงอาทิตย์และดวงจันทร์", "vi": "Anh em trở thành mặt trời và mặt trăng",
        },
        "summary": {
            "ko": "호랑이를 피해 하늘로 도망친 오누이가 해와 달이 된 이야기",
            "en": "Two siblings flee a tiger and become the sun and the moon",
            "ja": "トラから逃げた兄妹が天に昇り、太陽と月になった話",
            "zh": "兄妹为躲避老虎逃到天上,变成太阳和月亮的故事",
            "th": "เรื่องราวพี่น้องที่หนีเสือขึ้นสวรรค์และกลายเป็นดวงอาทิตย์กับดวงจันทร์",
            "vi": "Câu chuyện hai anh em trốn hổ lên trời và trở thành mặt trời, mặt trăng",
        },
        "text": {
            "ko": (
                "옛날 어느 산골 마을에 홀어머니와 오누이가 살았어요. 어느 날 어머니가 "
                "떡을 팔러 고개를 넘다가 호랑이를 만났어요. 호랑이는 떡을 하나씩 빼앗아 "
                "먹으면서 \"떡 하나 주면 안 잡아먹지\"라고 했지만, 결국 어머니를 잡아먹고 "
                "어머니 옷을 입은 채 집으로 찾아갔어요.\n\n"
                "낯선 기척을 느낀 오누이는 문틈으로 호랑이의 발톱을 보고 어머니가 아니라는 "
                "걸 눈치챘어요. 둘은 뒷마당 우물가 큰 나무 위로 도망쳤고, 호랑이가 쫓아오자 "
                "하늘을 향해 빌었어요. \"하늘님, 우리를 살리시려거든 새 동아줄을 내려주시고, "
                "죽이시려거든 썩은 동아줄을 내려주세요.\" 하늘에서 튼튼한 동아줄이 내려와 "
                "오누이는 하늘로 올라갔고, 뒤따라 빈 오누이는 썩은 동아줄을 잡아 수수밭에 "
                "떨어졌다고 해요. 그래서 수숫대 밑동이 붉다는 이야기가 전해져요.\n\n"
                "하늘에 오른 오누이는 각각 해와 달이 되었어요. 처음엔 동생이 밤이 무서워 "
                "울자, 오빠가 낮에는 자기가 해가 되고 동생은 달이 되게 해주었다고도 하고, "
                "달이 된 누이가 사람들이 자신을 쳐다보는 게 부끄러워 빛을 강하게 뿜어 "
                "쳐다볼 수 없게 만들었다는 이야기도 함께 전해져요."
            ),
            "en": (
                "Long ago, in a mountain village, a widowed mother lived with her two "
                "children. One day, while crossing a mountain pass to sell rice cakes, she "
                "met a tiger. The tiger demanded a cake at each turn, saying \"Give me one "
                "and I won't eat you\" — but in the end it ate her anyway, put on her "
                "clothes, and went to her house pretending to be her.\n\n"
                "Sensing something was wrong, the siblings peeked through the door and saw "
                "the tiger's claws. They fled to a tall tree by the well, and as the tiger "
                "climbed after them, they prayed to the sky: \"Heaven, if you mean to save "
                "us, send down a new rope. If not, send a rotten one.\" A sturdy rope "
                "descended and lifted the siblings to the sky, while the tiger grabbed a "
                "rotten rope that snapped, sending it crashing into a sorghum field — which "
                "is why sorghum stalks are said to be red at the base to this day.\n\n"
                "Once in the sky, the siblings became the sun and the moon. One version says "
                "the younger sibling was afraid of the dark, so the older one became the sun "
                "and let her become the moon instead; another says the moon, embarrassed by "
                "everyone staring up at her, shone so brightly that no one could look at her "
                "directly anymore."
            ),
            "ja": (
                "昔、ある山里の村に、夫を亡くした母と二人の子どもが暮らしていました。ある日、"
                "母が餅を売りに峠を越えていると、トラに出会いました。トラは峠を越えるたびに"
                "「餅を一つくれたら食べないでやる」と言って餅を奪って食べましたが、結局は母を"
                "食べてしまい、母の服を着て子どもたちの家に向かい、母のふりをしました。\n\n"
                "何かがおかしいと感じた兄妹は、戸の隙間からトラの爪を見て、母ではないと"
                "気づきました。二人は裏庭の井戸のそばにある大きな木に逃げ登り、トラが追いかけて"
                "くると空に向かって祈りました。「天の神様、私たちを助けてくださるなら新しい縄を、"
                "そうでないなら腐った縄を下ろしてください。」すると丈夫な縄が天から下りてきて"
                "兄妹を空へと引き上げ、後を追ったトラは腐った縄をつかんでしまい、切れてキビ畑に"
                "落ちたと言われています。今でもキビの茎の根元が赤いのはそのためだと伝えられて"
                "います。\n\n"
                "空に昇った兄妹はそれぞれ太陽と月になりました。ある話では、妹が夜を怖がったので、"
                "兄が太陽になり妹を月にしてあげたと言われ、また別の話では、月になった妹が"
                "人々に見つめられるのを恥ずかしく思い、まぶしい光を放って誰も直視できないように"
                "したとも伝えられています。"
            ),
            "zh": (
                "很久以前,在一个山村里,住着一位寡居的母亲和她的两个孩子。一天,母亲翻山去卖"
                "年糕,途中遇到了一只老虎。老虎每次都说\"给我一块年糕,我就不吃你\",一路抢走"
                "年糕吃掉,可最后还是把母亲吃掉了,还穿上她的衣服,假扮成母亲去了家里。\n\n"
                "察觉到不对劲的兄妹从门缝里看到了老虎的爪子,这才发现来的不是母亲。两人逃到"
                "后院井边的一棵大树上,老虎追来时,他们向天祈祷:\"天啊,如果您要救我们,就放下"
                "新绳子;如果要害我们,就放下烂绳子。\"于是天上垂下一根结实的绳子,把兄妹俩拉上了"
                "天,而随后追来的老虎抓住的却是一根烂绳子,绳子断裂,老虎摔进了高粱地里——据说"
                "这就是高粱秆根部发红的由来。\n\n"
                "升上天空后,兄妹俩分别变成了太阳和月亮。一种说法是,妹妹害怕黑夜,于是哥哥变成"
                "太阳,让妹妹当月亮;另一种说法则是,变成月亮的妹妹因为害羞人们总盯着自己看,"
                "便发出耀眼的光芒,让人无法直视。"
            ),
            "th": (
                "กาลครั้งหนึ่ง ในหมู่บ้านบนภูเขาแห่งหนึ่ง มีแม่ม่ายอาศัยอยู่กับลูกสองคน "
                "วันหนึ่งขณะที่แม่เดินข้ามภูเขาไปขายขนมข้าว เธอพบกับเสือตัวหนึ่ง เสือพูดทุกครั้งว่า "
                "\"ให้ขนมฉันชิ้นหนึ่งแล้วจะไม่กินเธอ\" พลางแย่งขนมกินไปเรื่อยๆ แต่สุดท้ายก็กินแม่จนหมด "
                "แล้วสวมเสื้อผ้าของแม่ปลอมตัวไปที่บ้านเด็กทั้งสอง\n\n"
                "พี่น้องรู้สึกว่ามีอะไรผิดปกติ จึงมองผ่านช่องประตูและเห็นกรงเล็บของเสือ จึงรู้ว่าไม่ใช่แม่ "
                "ทั้งสองจึงหนีขึ้นไปบนต้นไม้ใหญ่ข้างบ่อน้ำหลังบ้าน เมื่อเสือไล่ตามขึ้นมา พวกเขาจึงอธิษฐาน"
                "ต่อฟ้า \"ท่านสวรรค์ หากจะช่วยชีวิตเรา ขอให้หย่อนเชือกเส้นใหม่ลงมา แต่ถ้าจะให้เราตาย "
                "ขอให้หย่อนเชือกที่ผุลงมา\" แล้วเชือกที่แข็งแรงก็หย่อนลงมาจากฟ้า พาพี่น้องขึ้นสู่สวรรค์ "
                "ส่วนเสือที่ไล่ตามคว้าเชือกที่ผุ เชือกขาดตกลงไปในไร่ข้าวฟ่าง จึงเล่าขานกันว่านี่คือเหตุผลที่"
                "โคนต้นข้าวฟ่างมีสีแดงมาจนถึงทุกวันนี้\n\n"
                "เมื่อขึ้นสู่ท้องฟ้าแล้ว พี่น้องทั้งสองก็กลายเป็นดวงอาทิตย์และดวงจันทร์ตามลำดับ "
                "บางเรื่องเล่าว่าน้องสาวกลัวความมืด พี่ชายจึงยอมเป็นดวงอาทิตย์แล้วให้น้องเป็นดวงจันทร์"
                "แทน ส่วนอีกเรื่องเล่าว่าน้องสาวที่กลายเป็นดวงจันทร์รู้สึกอายที่ผู้คนจ้องมองตน "
                "จึงเปล่งแสงจ้าจนไม่มีใครมองตรงๆ ได้"
            ),
            "vi": (
                "Ngày xửa ngày xưa, ở một ngôi làng miền núi, có một người mẹ góa sống cùng "
                "hai người con. Một hôm, khi đang băng qua đèo để đi bán bánh gạo, người mẹ gặp "
                "một con hổ. Con hổ mỗi lần đều nói \"đưa ta một cái bánh thì ta sẽ không ăn thịt "
                "ngươi\" rồi cướp lấy bánh ăn dần, nhưng cuối cùng vẫn ăn thịt người mẹ, khoác áo "
                "của bà rồi giả làm mẹ đến nhà hai đứa trẻ.\n\n"
                "Cảm thấy có điều gì đó bất thường, hai anh em nhìn qua khe cửa và thấy móng vuốt "
                "của hổ, mới nhận ra đó không phải là mẹ. Cả hai chạy trốn lên một cây to bên "
                "giếng ở sân sau, và khi hổ trèo đuổi theo, họ cầu khấn trời: \"Trời ơi, nếu người "
                "muốn cứu chúng con thì xin thả xuống sợi dây thừng mới, còn nếu muốn chúng con "
                "chết thì xin thả xuống sợi dây mục.\" Một sợi dây chắc chắn từ trời thả xuống, "
                "đưa hai anh em lên trời, còn con hổ đuổi theo sau nắm phải sợi dây mục, dây đứt "
                "khiến nó rơi xuống ruộng cao lương — người ta kể rằng đó là lý do vì sao gốc thân "
                "cây cao lương có màu đỏ cho đến ngày nay.\n\n"
                "Sau khi lên đến trời, hai anh em lần lượt trở thành mặt trời và mặt trăng. Có dị "
                "bản kể rằng người em sợ bóng tối nên người anh đã trở thành mặt trời, nhường cho "
                "em làm mặt trăng; một dị bản khác lại kể rằng cô em trở thành mặt trăng vì ngại "
                "ngùng khi bị mọi người nhìn chằm chằm nên đã tỏa ánh sáng rực rỡ đến mức không ai "
                "có thể nhìn thẳng vào được nữa."
            ),
        },
    },
    "byeoljubujeon": {
        "order": 1,
        "free": False,
        "category": "folktale",
        "title": {
            "ko": "별주부전 (토끼전)", "en": "The Rabbit and the Turtle (Byeoljubujeon)",
            "ja": "ウサギとカメ(ピョルジュブジョン)", "zh": "兔子与乌龟(鳖主簿传)",
            "th": "กระต่ายกับเต่า (เพียลจูบูจอน)", "vi": "Thỏ và Rùa (Byeoljubujeon)",
        },
        "summary": {
            "ko": "용왕의 병을 고치러 토끼 간을 구하러 간 자라와 꾀 많은 토끼 이야기",
            "en": "A turtle sent to fetch a rabbit's liver to cure the Dragon King",
            "ja": "竜王の病を治すためウサギの肝を取りに行ったカメの話",
            "zh": "乌龟奉命去取兔肝为龙王治病的故事",
            "th": "เต่าที่ถูกส่งไปเอาตับกระต่ายมารักษาโรคของพญามังกร",
            "vi": "Chuyện con rùa được cử đi lấy gan thỏ để chữa bệnh cho Long Vương",
        },
        "text": {
            "ko": (
                "용궁의 용왕이 큰 병에 걸렸는데, 명약이라고는 오직 토끼의 간뿐이라는 "
                "말을 들었어요. 용왕은 신하들 중 자라(별주부)를 뭍으로 보내 토끼를 데려오게 "
                "했어요. 자라는 산속에서 토끼를 만나 \"용궁에 가면 벼슬도 주고 좋은 곳에서 "
                "살게 해주겠다\"고 꾀어 등에 태워 용궁으로 데려갔어요.\n\n"
                "용궁에 도착한 토끼는 그제야 자기 간을 빼먹으려 한다는 사실을 알고 크게 "
                "놀랐어요. 하지만 침착하게 \"제 간은 워낙 귀한 약이라 평소엔 몸 밖에 꺼내 "
                "산속 바위 위에 말려 둔다\"고 둘러댔어요. 용왕은 그 말을 믿고 자라에게 "
                "토끼를 다시 뭍으로 데려가 간을 가져오라고 시켰어요.\n\n"
                "뭍에 도착하자마자 토끼는 냅다 산속으로 도망쳤어요. \"간을 빼놓고 다니는 "
                "동물이 세상에 어디 있느냐\"며 자라를 놀리고는 유유히 사라졌다고 해요. "
                "이 이야기는 위기 앞에서도 침착하게 꾀를 내면 살길이 있다는 교훈으로 "
                "지금도 즐겨 이야기돼요."
            ),
            "en": (
                "The Dragon King of the sea fell gravely ill, and the only cure, his healers "
                "said, was a rabbit's liver. He sent his turtle minister, Byeoljubu, up to "
                "land to fetch one. The turtle found a rabbit in the mountains and lured it "
                "with promises of a fine title and a comfortable life in the undersea "
                "palace, carrying it back on his shell.\n\n"
                "Once inside the palace, the rabbit realized in horror that its liver was "
                "about to be cut out. Thinking fast, it calmly claimed that rabbits keep "
                "their livers outside their bodies, drying them on a rock in the mountains, "
                "and that its own liver was currently back on land. The Dragon King believed "
                "the story and ordered the turtle to carry the rabbit back to fetch it.\n\n"
                "The moment they reached the shore, the rabbit bolted into the mountains, "
                "laughing that no animal in the world keeps its liver lying around outside "
                "its body. The story is still told today as a lesson that quick wit can "
                "save you even in the most hopeless situation."
            ),
            "ja": (
                "竜宮の竜王が重い病にかかり、医者たちは「治す薬はウサギの肝しかない」と"
                "言いました。竜王は家臣のカメ(ピョルジュブ)を陸へ送り、ウサギを連れてくるよう"
                "命じました。カメは山でウサギを見つけると、「竜宮に行けば高い位を授け、良い"
                "暮らしをさせてあげよう」と言葉巧みに誘い、甲羅に乗せて竜宮へ連れて行きました。\n\n"
                "竜宮に着いたウサギは、自分の肝を取られそうになっていることに気づき、"
                "青ざめました。しかし冷静に、「私たち兎は肝をいつも体の外に出して、山の岩の上で"
                "干しているのです。今、肝は陸に置いてきてしまいました」と嘘をつきました。"
                "竜王はその話を信じ、カメに命じてウサギをもう一度陸へ送り、肝を取りに"
                "行かせました。\n\n"
                "岸に着くやいなや、ウサギはさっと山へ逃げ込み、「肝を体の外に出しておく動物"
                "なんて、この世のどこにいるものか」と笑いながら姿を消しました。この話は、"
                "どんな絶体絶命の状況でも冷静な知恵があれば道は開けるという教訓として、"
                "今も語り継がれています。"
            ),
            "zh": (
                "龙宫的龙王身患重病,御医说唯一的良药就是兔子的肝。龙王便派臣子鳖主簿(乌龟)"
                "前往陆地寻找兔子。乌龟在山中找到一只兔子,骗它说\"去龙宫会封你官职,让你过上"
                "好日子\",便把兔子驮在背上带回了龙宫。\n\n"
                "到了龙宫的兔子这才惊恐地发现,原来自己是要被挖肝的。它急中生智,若无其事地说:"
                "\"我们兔子的肝平时都放在体外,晒在山上的石头上。我的肝现在正好留在陆地上呢。\""
                "龙王信以为真,便命乌龟再次驮着兔子回陆地取肝。\n\n"
                "一到岸边,兔子立刻逃进山里,一边笑一边说:\"世上哪有把肝放在体外的动物呢?\""
                "然后扬长而去。这个故事至今仍被人们津津乐道,教人即便身处绝境,只要沉着机智也能"
                "找到活路。"
            ),
            "th": (
                "พญามังกรแห่งเมืองบาดาลล้มป่วยหนัก หมอหลวงบอกว่ายาที่จะรักษาได้มีเพียงตับกระต่าย"
                "เท่านั้น พญามังกรจึงส่งเสนาบดีเต่า (เพียลจูบู) ขึ้นบกไปตามหากระต่ายมา เต่าพบกระต่าย"
                "ตัวหนึ่งบนภูเขา จึงล่อลวงว่า \"ถ้าไปเมืองบาดาลจะได้รับตำแหน่งใหญ่โตและใช้ชีวิตสุขสบาย\" "
                "แล้วพากระต่ายขึ้นหลังพาไปยังวังบาดาล\n\n"
                "เมื่อมาถึงวังบาดาล กระต่ายจึงตกใจสุดขีดเมื่อรู้ว่าตนกำลังจะถูกผ่าเอาตับ แต่มันคิดเร็ว"
                "และพูดอย่างใจเย็นว่า \"พวกกระต่ายเรามักเอาตับออกมาผึ่งไว้บนก้อนหินในภูเขาเสมอ "
                "ตอนนี้ตับของข้าอยู่บนบกพอดี\" พญามังกรหลงเชื่อคำโกหกนี้ จึงสั่งให้เต่าพากระต่าย"
                "กลับไปเอาตับมา\n\n"
                "พอถึงฝั่งเท่านั้น กระต่ายก็รีบวิ่งหนีเข้าป่าทันที พลางหัวเราะและพูดว่า \"สัตว์ที่ไหนในโลก"
                "จะเอาตับไว้นอกตัวกันล่ะ\" แล้วก็หายลับไป เรื่องนี้ยังคงเล่าขานกันมาจนถึงทุกวันนี้ "
                "เป็นบทเรียนว่าปัญญาไหวพริบสามารถช่วยชีวิตได้แม้ในสถานการณ์ที่สิ้นหวังที่สุด"
            ),
            "vi": (
                "Long Vương ở Long Cung lâm bệnh nặng, các thầy thuốc nói rằng phương thuốc duy "
                "nhất là gan thỏ. Long Vương bèn cử vị quan rùa của mình, Byeoljubu, lên đất "
                "liền để tìm thỏ. Con rùa tìm thấy một con thỏ trên núi và dụ dỗ nó bằng lời hứa "
                "về một chức tước cao quý và cuộc sống sung sướng dưới thủy cung, rồi cõng thỏ "
                "trên lưng mang về.\n\n"
                "Vừa vào đến cung điện, con thỏ hoảng hốt nhận ra gan mình sắp bị mổ lấy ra. Nó "
                "nhanh trí, bình tĩnh nói dối rằng loài thỏ luôn để gan bên ngoài cơ thể, phơi "
                "trên tảng đá trong núi, và gan của nó hiện đang ở trên đất liền. Long Vương tin "
                "lời, liền ra lệnh cho rùa đưa thỏ trở lại đất liền để lấy gan.\n\n"
                "Vừa đặt chân lên bờ, con thỏ liền chạy thẳng vào núi, vừa cười vừa nói rằng "
                "chẳng có con vật nào trên đời lại để gan ở ngoài cơ thể cả. Câu chuyện này đến "
                "nay vẫn được kể lại như một bài học rằng sự nhanh trí có thể cứu ta ngay cả "
                "trong tình huống tuyệt vọng nhất."
            ),
        },
    },
    "heungbu_nolbu": {
        "order": 2,
        "free": False,
        "category": "folktale",
        "title": {
            "ko": "흥부와 놀부", "en": "Heungbu and Nolbu",
            "ja": "フンブとノルブ", "zh": "兴夫与孬夫",
            "th": "ฮึงบูกับโนลบู", "vi": "Heungbu và Nolbu",
        },
        "summary": {
            "ko": "제비 다리를 고쳐준 착한 흥부와 욕심 많은 형 놀부 이야기",
            "en": "A kind brother, a greedy one, and a swallow who repays a favor",
            "ja": "恩返しをするツバメと、優しい弟・欲深い兄の話",
            "zh": "一只报恩的燕子,一个善良的弟弟和一个贪婪的哥哥",
            "th": "นกนางแอ่นที่ตอบแทนบุญคุณ กับพี่ชายผู้โลภและน้องชายผู้ใจดี",
            "vi": "Chuyện chim én báo ơn, người em tốt bụng và người anh tham lam",
        },
        "text": {
            "ko": (
                "옛날 형제가 있었어요. 형 놀부는 부모의 재산을 혼자 다 차지하고 동생 "
                "흥부를 내쫓았어요. 가난했지만 마음씨 착한 흥부는 어느 날 다리가 부러진 "
                "제비를 발견하고 정성껏 치료해 날려 보냈어요.\n\n"
                "이듬해 봄, 그 제비가 박씨 하나를 물어다 주었어요. 흥부가 심어 기른 박에서 "
                "쌀과 금은보화가 쏟아져 나와 흥부네는 큰 부자가 되었어요. 소문을 들은 "
                "놀부는 일부러 제비 다리를 부러뜨렸다가 고쳐준 뒤 박씨를 받아 심었는데, "
                "놀부의 박에서는 도깨비와 벌이 나와 재산을 다 빼앗기고 말았어요.\n\n"
                "결국 놀부는 크게 뉘우쳤고, 흥부는 형을 원망하지 않고 재산을 나눠주며 "
                "함께 살았다고 해요. 착하게 살면 복이 오고, 욕심을 부리면 화를 입는다는 "
                "교훈을 담은 대표적인 한국 옛이야기예요."
            ),
            "en": (
                "There once were two brothers. The elder, Nolbu, seized their parents' "
                "entire inheritance and threw his younger brother Heungbu out of the house. "
                "Poor but kind-hearted, Heungbu one day found a swallow with a broken leg "
                "and nursed it carefully back to health before setting it free.\n\n"
                "The next spring, that swallow returned carrying a single gourd seed. "
                "Heungbu planted it, and when the gourd grew and split open, it poured out "
                "rice and treasure, making his family wealthy overnight. Hearing this, "
                "Nolbu deliberately broke a swallow's leg just so he could \"heal\" it and "
                "receive a seed of his own — but when his gourd split open, goblins and "
                "swarms of bees poured out instead, stripping him of everything he owned.\n\n"
                "Nolbu was left deeply repentant, and Heungbu, bearing no grudge, shared his "
                "fortune with his brother so they could live together again. It's one of "
                "Korea's best-loved folktales, teaching that kindness is rewarded and greed "
                "brings ruin."
            ),
            "ja": (
                "昔、二人の兄弟がいました。兄のノルブは両親の財産を独り占めし、弟のフンブを"
                "家から追い出してしまいました。貧しくても心優しいフンブは、ある日足を骨折した"
                "ツバメを見つけ、丁寧に治療して空へ放してあげました。\n\n"
                "翌年の春、そのツバメが一粒のヒョウタンの種をくわえて戻ってきました。フンブが"
                "それを植えて育てると、実ったヒョウタンを割ったところ米や金銀財宝がどっと出て"
                "きて、フンブの家は一夜にして大金持ちになりました。それを聞いたノルブは、"
                "わざとツバメの足を折って「治してやった」ふりをし、自分も種をもらいました。"
                "しかしノルブのヒョウタンを割ると、中からトッケビ(鬼)や蜂の大群が出てきて、"
                "財産をすべて奪われてしまいました。\n\n"
                "ノルブは深く反省し、フンブは兄を恨むことなく財産を分け与え、再び一緒に"
                "暮らしたと言われています。善行には福が訪れ、欲を出せば災いを招くという教えを"
                "込めた、韓国で最も愛されている昔話の一つです。"
            ),
            "zh": (
                "从前有兄弟二人。哥哥孬夫独占了父母的全部财产,把弟弟兴夫赶出了家门。虽然"
                "贫穷,兴夫却心地善良,一天他发现一只摔断了腿的燕子,便悉心照料,治好后将它"
                "放飞。\n\n"
                "第二年春天,那只燕子叼来一颗葫芦种子。兴夫把它种下,葫芦长成剖开后,里面竟"
                "涌出大米和金银财宝,兴夫家一夜之间变得富有起来。孬夫听说后,故意折断一只"
                "燕子的腿,再\"治好\"它,想借此也得到种子。可他的葫芦剖开后,涌出的却是鬼怪和"
                "成群的蜜蜂,把他的家产洗劫一空。\n\n"
                "孬夫因此深刻悔悟,兴夫也毫不记恨,把财产分给哥哥,兄弟俩重新一起生活。这是"
                "韩国最受喜爱的民间故事之一,教导人们行善得福、贪婪招祸的道理。"
            ),
            "th": (
                "กาลครั้งหนึ่งมีพี่น้องสองคน พี่ชายชื่อโนลบูยึดทรัพย์สมบัติของพ่อแม่ไว้คนเดียวแล้วไล่"
                "น้องชายฮึงบูออกจากบ้าน ฮึงบูแม้จะยากจนแต่มีจิตใจดี วันหนึ่งเขาพบนกนางแอ่นขาหัก"
                "ตัวหนึ่ง จึงรักษาอย่างตั้งใจจนหายดีแล้วปล่อยมันไป\n\n"
                "ฤดูใบไม้ผลิปีถัดมา นกนางแอ่นตัวนั้นก็บินกลับมาพร้อมเมล็ดน้ำเต้าเมล็ดหนึ่ง ฮึงบูปลูก"
                "มันไว้ และเมื่อผลน้ำเต้าโตขึ้นแล้วผ่าออก ก็มีข้าวสารและเงินทองไหลออกมาเต็มไปหมด "
                "ทำให้ครอบครัวฮึงบูร่ำรวยขึ้นในชั่วข้ามคืน โนลบูได้ยินเรื่องนี้ก็จงใจหักขานกนางแอ่น"
                "ตัวหนึ่งแล้วแกล้ง \"รักษา\" มันเพื่อจะได้เมล็ดน้ำเต้าเช่นกัน แต่เมื่อผ่าน้ำเต้าของโนลบู"
                "ออก กลับมีปีศาจและฝูงผึ้งพุ่งออกมาแทน ทำให้ทรัพย์สินทั้งหมดของเขาถูกทำลายจนหมด"
                "สิ้น\n\n"
                "โนลบูสำนึกผิดอย่างสุดซึ้ง ส่วนฮึงบูก็ไม่ถือโกรธพี่ชาย กลับแบ่งปันทรัพย์สมบัติให้และใช้"
                "ชีวิตอยู่ร่วมกันอีกครั้ง นี่คือหนึ่งในนิทานพื้นบ้านที่คนเกาหลีรักมากที่สุด สอนว่าความดี"
                "นำมาซึ่งโชคลาภ ส่วนความโลภนำมาซึ่งหายนะ"
            ),
            "vi": (
                "Ngày xưa có hai anh em. Người anh, Nolbu, chiếm hết toàn bộ gia tài của cha mẹ "
                "và đuổi người em Heungbu ra khỏi nhà. Tuy nghèo nhưng tốt bụng, một hôm Heungbu "
                "tìm thấy một con chim én bị gãy chân, anh đã tận tình chữa trị cho nó lành rồi "
                "thả nó bay đi.\n\n"
                "Mùa xuân năm sau, con chim én ấy quay lại tha theo một hạt bầu. Heungbu đem "
                "trồng, và khi quả bầu lớn lên, bổ ra thì gạo và châu báu tuôn trào, khiến gia "
                "đình anh giàu có chỉ sau một đêm. Nghe vậy, Nolbu cố tình bẻ gãy chân một con "
                "chim én rồi giả vờ \"chữa trị\" để cũng được nhận hạt giống — nhưng khi bổ quả "
                "bầu của mình ra, thứ tuôn ra lại là yêu quái và đàn ong, cướp sạch mọi thứ hắn "
                "có.\n\n"
                "Nolbu vô cùng hối hận, còn Heungbu không hề oán trách mà chia sẻ gia sản cho "
                "anh trai để cả hai lại sống cùng nhau. Đây là một trong những câu chuyện dân "
                "gian được yêu thích nhất của Hàn Quốc, dạy rằng lòng tốt sẽ được đền đáp còn "
                "lòng tham sẽ chuốc lấy tai họa."
            ),
        },
    },
    "kongjwi_patjwi": {
        "order": 3,
        "free": False,
        "category": "folktale",
        "title": {
            "ko": "콩쥐팥쥐", "en": "Kongjwi and Patjwi",
            "ja": "コンジとパッジ", "zh": "孔吉和芭吉",
            "th": "คงจวีกับพัดจวี", "vi": "Kongjwi và Patjwi",
        },
        "summary": {
            "ko": "계모와 이복동생의 구박을 이겨내고 행복을 찾은 콩쥐 이야기",
            "en": "A Korean Cinderella-like tale of kindness overcoming cruelty",
            "ja": "韓国版シンデレラともいわれる、優しさが試練を乗り越える物語",
            "zh": "韩国版\"灰姑娘\",讲述善良战胜苦难的故事",
            "th": "นิทานซินเดอเรลล่าฉบับเกาหลี ว่าด้วยความใจดีที่เอาชนะความโหดร้าย",
            "vi": "Câu chuyện kiểu Lọ Lem của Hàn Quốc, nơi lòng tốt vượt qua nghịch cảnh",
        },
        "text": {
            "ko": (
                "콩쥐는 어릴 때 어머니를 여의고 계모와 이복동생 팥쥐와 함께 살았어요. "
                "계모는 콩쥐에게만 힘든 일을 시키고 팥쥐만 예뻐했어요. 나무 호미로 돌밭을 "
                "매라거나, 밑 빠진 독에 물을 채우라는 등 콩쥐에게 불가능해 보이는 일들을 "
                "시켰지만, 그때마다 두꺼비와 참새 같은 동물들이 나타나 콩쥐를 도와주었어요.\n\n"
                "마을 잔치에 가고 싶었지만 계모가 또 어려운 일을 시켜 갈 수 없었던 콩쥐는 "
                "동물들의 도움으로 일을 끝내고 선녀가 준 옷과 꽃신을 신고 잔치에 갔어요. "
                "급히 돌아가다 꽃신 한 짝을 잃어버렸는데, 그 신발을 주운 감사(고을 원님)가 "
                "신발 주인을 찾아 콩쥐를 아내로 맞이했다고 해요.\n\n"
                "서양의 신데렐라와 닮은 구조로 자주 비교되는 이야기지만, 두꺼비·참새 등 "
                "자연물의 도움이라는 한국적인 색채가 담겨 있는 것이 특징이에요."
            ),
            "en": (
                "Kongjwi lost her mother young and grew up with a cruel stepmother and a "
                "stepsister, Patjwi, who was always favored. The stepmother gave Kongjwi "
                "impossible chores — weeding a rocky field with a wooden hoe, filling a "
                "jar with a hole in the bottom — but each time, animals like a toad or a "
                "flock of sparrows appeared to help her finish.\n\n"
                "When a village feast came around and her stepmother again tried to keep "
                "her home with more chores, the animals helped Kongjwi finish in time, and "
                "a heavenly maiden gave her fine clothes and flower-embroidered shoes to "
                "wear. Rushing home from the feast, she lost one shoe — which was later "
                "found by the local magistrate, who searched for its owner and made "
                "Kongjwi his wife.\n\n"
                "The story is often compared to Cinderella for its shape, but its distinctly "
                "Korean touch is in how nature itself — toads, sparrows, the land — steps in "
                "to help the kind and the wronged."
            ),
            "ja": (
                "コンジは幼くして母を亡くし、意地悪な継母と、いつも可愛がられる義理の妹"
                "パッジと共に育ちました。継母はコンジにばかり、木製のくわで石だらけの畑を"
                "耕させたり、底の抜けた甕に水を満たさせたりと、無理難題を押し付けました。"
                "しかしそのたびに、ヒキガエルやスズメの群れなど動物たちが現れ、コンジを"
                "助けてくれました。\n\n"
                "村の宴に行きたかったコンジでしたが、継母がまた無理な仕事を言いつけて"
                "行かせまいとしました。それでも動物たちの助けで仕事を終えたコンジは、"
                "天女からもらった美しい服と花模様の靴を履いて宴に出かけました。急いで帰る"
                "途中、靴を片方落としてしまい、それを拾った地方の役人が持ち主を探し、コンジ"
                "を妻に迎えたと言われています。\n\n"
                "この物語はしばしばシンデレラと比較されますが、ヒキガエルやスズメ、大地と"
                "いった自然そのものが、心優しく虐げられた者を助けに来るところに、韓国らしい"
                "独特な色合いがあります。"
            ),
            "zh": (
                "孔吉幼年丧母,和刻薄的继母以及一直被偏爱的继妹芭吉一起长大。继母总是给"
                "孔吉派不可能完成的活儿——用木锄头翻满是石头的地、往破了洞的水缸里灌满水——"
                "但每次都会有蟾蜍或成群的麻雀出现帮她完成。\n\n"
                "村里办宴席时,继母又故意给她安排杂活想让她去不成,但在动物们的帮助下,"
                "孔吉及时完成了任务,还得到仙女赠送的华服和绣花鞋去赴宴。匆忙回家途中,她"
                "掉了一只鞋——后来被当地官员捡到,官员四处寻找失主,最终娶孔吉为妻。\n\n"
                "这个故事常被拿来与灰姑娘相比,但其独特的韩国色彩在于——蟾蜍、麻雀、土地"
                "这些自然万物,会亲自出手帮助善良而受委屈的人。"
            ),
            "th": (
                "คงจวีสูญเสียแม่ตั้งแต่เด็ก และเติบโตมากับแม่เลี้ยงใจร้ายกับน้องสาวต่างพ่อ พัดจวี "
                "ที่แม่เลี้ยงรักมากกว่าเสมอ แม่เลี้ยงมักสั่งให้คงจวีทำงานที่แทบเป็นไปไม่ได้ เช่น "
                "ถางดินที่เต็มไปด้วยหินด้วยจอบไม้ หรือตักน้ำใส่ไหที่มีรูรั่ว แต่ทุกครั้งก็จะมีสัตว์อย่าง"
                "คางคกหรือฝูงนกกระจอกมาช่วยเธอจนสำเร็จ\n\n"
                "เมื่อถึงงานเลี้ยงในหมู่บ้าน แม่เลี้ยงก็พยายามกักตัวคงจวีไว้ที่บ้านด้วยงานเพิ่มอีก "
                "แต่สัตว์ต่างๆ ก็ช่วยให้เธอทำงานเสร็จทันเวลา และนางฟ้าได้มอบเสื้อผ้าสวยงามกับ"
                "รองเท้าปักลายดอกไม้ให้เธอสวมไปงานเลี้ยง ระหว่างรีบกลับบ้าน เธอทำรองเท้าหลุด"
                "หายไปข้างหนึ่ง ซึ่งต่อมาเจ้าเมืองท้องถิ่นเก็บได้และตามหาเจ้าของ จนได้รับคงจวีมาเป็น"
                "ภรรยา\n\n"
                "เรื่องนี้มักถูกเปรียบเทียบกับซินเดอเรลล่าเพราะโครงเรื่องคล้ายกัน แต่สิ่งที่เป็น"
                "เอกลักษณ์แบบเกาหลีคือธรรมชาติเอง ไม่ว่าจะเป็นคางคก นกกระจอก หรือแผ่นดิน "
                "ต่างเข้ามาช่วยเหลือผู้ที่ใจดีและถูกรังแก"
            ),
            "vi": (
                "Kongjwi mồ côi mẹ từ nhỏ và lớn lên cùng người mẹ kế độc ác và cô em cùng cha "
                "khác mẹ, Patjwi, người luôn được cưng chiều. Mẹ kế giao cho Kongjwi những việc "
                "tưởng chừng bất khả thi — nhổ cỏ trên cánh đồng đầy đá bằng cuốc gỗ, đổ đầy "
                "nước vào cái vại thủng đáy — nhưng lần nào cũng có những con vật như cóc hay "
                "đàn chim sẻ xuất hiện giúp cô hoàn thành.\n\n"
                "Khi làng mở hội, mẹ kế lại tìm cách giữ cô ở nhà bằng thêm việc vặt, nhưng các "
                "con vật đã giúp Kongjwi hoàn thành kịp lúc, và một tiên nữ đã ban cho cô quần "
                "áo đẹp cùng đôi giày thêu hoa để dự hội. Trên đường vội vã trở về, cô đánh rơi "
                "một chiếc giày — sau đó được vị quan huyện nhặt được, ông đi tìm chủ nhân của "
                "nó và cưới Kongjwi làm vợ.\n\n"
                "Câu chuyện thường được so sánh với Lọ Lem vì cấu trúc tương tự, nhưng nét đặc "
                "trưng Hàn Quốc nằm ở chỗ chính thiên nhiên — cóc, chim sẻ, đất đai — đã ra tay "
                "giúp đỡ người tốt bụng và chịu oan ức."
            ),
        },
    },
    "sejong": {
        "order": 4,
        "free": False,
        "category": "figure",
        "title": {
            "ko": "세종대왕", "en": "King Sejong the Great",
            "ja": "世宗大王", "zh": "世宗大王",
            "th": "กษัตริย์เซจงมหาราช", "vi": "Vua Sejong Đại đế",
        },
        "summary": {
            "ko": "한글을 창제한 조선의 4대 왕, 백성을 위한 정치를 펼친 성군",
            "en": "The Joseon king who created Hangul and ruled for the people",
            "ja": "ハングルを作り、民のための政治を行った朝鮮第4代王",
            "zh": "创制韩文字母、施行仁政的朝鲜第四代国王",
            "th": "กษัตริย์องค์ที่ 4 แห่งโชซอนผู้ทรงประดิษฐ์ฮันกึลและปกครองเพื่อประชาชน",
            "vi": "Vị vua đời thứ tư của Joseon đã sáng tạo chữ Hangul và trị vì vì dân",
        },
        "text": {
            "ko": (
                "세종대왕(1397~1450)은 조선의 4대 왕으로, 한국 역사에서 가장 존경받는 "
                "인물 중 한 명이에요. 당시 백성들은 어려운 한자를 배우지 못해 글을 읽고 "
                "쓰지 못하는 경우가 많았어요. 세종대왕은 \"백성이 쉽게 배워 날마다 쓰기에 "
                "편하게 하고자 한다\"며 학자들과 함께 소리 나는 대로 쓸 수 있는 새로운 "
                "문자, 훈민정음(오늘날의 한글)을 만들어 1446년에 반포했어요.\n\n"
                "한글 외에도 세종대왕은 과학·농업·군사 분야에서 큰 업적을 남겼어요. "
                "해시계 앙부일구, 물시계 자격루, 강우량을 재는 측우기 같은 발명품이 이 "
                "시기에 만들어졌고, 장영실 같은 인재를 신분에 관계없이 등용해 함께 "
                "일했어요.\n\n"
                "지금도 한글날(10월 9일)은 세종대왕의 한글 창제를 기념하는 국경일이고, "
                "그의 초상은 만원권 지폐와 서울 광화문 광장의 동상으로도 만날 수 있어요."
            ),
            "en": (
                "King Sejong (1397–1450), the fourth king of Joseon, is one of the most "
                "revered figures in Korean history. In his time, ordinary people had no "
                "practical way to read or write, since literacy required years of study in "
                "Chinese characters. Wanting a script \"easy for the people to learn and use "
                "every day,\" Sejong worked with scholars to create Hunminjeongeum — today's "
                "Hangul — a phonetic alphabet, and promulgated it in 1446.\n\n"
                "Beyond Hangul, Sejong's reign produced remarkable advances in science, "
                "agriculture, and defense: the sundial (angbu-ilgu), the water clock "
                "(jagyeongnu), and the world's first standardized rain gauge (cheugugi) were "
                "all developed under his rule, often by talented commoners like the engineer "
                "Jang Yeong-sil, whom Sejong promoted regardless of social class.\n\n"
                "Hangul Day (October 9) still celebrates his creation of the alphabet, and "
                "his portrait appears on the 10,000-won banknote, with a statue of him "
                "standing at Gwanghwamun Square in Seoul."
            ),
            "ja": (
                "世宗大王(1397〜1450)は朝鮮の第4代王で、韓国の歴史の中でも最も尊敬される"
                "人物の一人です。当時、庶民は漢字を何年も学ばなければ読み書きができず、"
                "実質的に文字を持てませんでした。世宗大王は「民が簡単に学び、日々使いやすい"
                "ように」という思いから、学者たちと共に音をそのまま表せる新しい文字、訓民正音"
                "(今日のハングル)を作り、1446年に公布しました。\n\n"
                "ハングルだけでなく、世宗大王の治世には科学・農業・軍事の分野でも目覚ましい"
                "発展がありました。日時計「仰釜日晷(アンブイルグ)」、水時計「自撃漏"
                "(チャギョンヌ)」、世界初の標準化された雨量計「測雨器(チュグギ)」などが"
                "この時代に発明され、身分に関係なく登用された技術者チャン・ヨンシルのような"
                "有能な人材が活躍しました。\n\n"
                "今でもハングルの日(10月9日)は世宗大王のハングル創製を記念する祝日で、彼の"
                "肖像は1万ウォン紙幣に描かれ、ソウルの光化門広場には彼の銅像が立っています。"
            ),
            "zh": (
                "世宗大王(1397~1450)是朝鲜的第四代国王,是韩国历史上最受尊敬的人物之一。"
                "当时百姓需要花费数年学习汉字才能读写,普通人几乎无法识字。世宗大王希望创造"
                "一种\"让百姓容易学习、方便日常使用\"的文字,于是与学者们一起创制了可以按发音"
                "书写的新文字——训民正音(即今天的韩文),并于1446年正式颁布。\n\n"
                "除了韩文之外,世宗大王在位期间还在科学、农业、军事等领域取得了显著成就。"
                "日晷\"仰釜日晷\"、水钟\"自击漏\"、世界上最早的标准化雨量计\"测雨器\"都是在这一"
                "时期发明的,许多都出自像蒋英实这样不分身份地位而被重用的能人之手。\n\n"
                "如今韩文日(10月9日)仍是纪念世宗大王创制韩文的节日,他的肖像印在一万韩元"
                "纸币上,首尔光化门广场也矗立着他的铜像。"
            ),
            "th": (
                "กษัตริย์เซจงมหาราช (ค.ศ. 1397-1450) กษัตริย์องค์ที่ 4 แห่งราชวงศ์โชซอน "
                "ทรงเป็นหนึ่งในบุคคลที่ได้รับความเคารพนับถือมากที่สุดในประวัติศาสตร์เกาหลี "
                "ในสมัยนั้นชาวบ้านทั่วไปไม่มีทางอ่านออกเขียนได้จริง เพราะการรู้หนังสือต้องใช้เวลา"
                "หลายปีในการเรียนอักษรจีน กษัตริย์เซจงทรงต้องการอักษรที่ \"ประชาชนเรียนรู้ได้ง่าย"
                "และใช้ได้สะดวกในชีวิตประจำวัน\" จึงทรงร่วมมือกับเหล่านักปราชญ์สร้างอักษรใหม่ที่"
                "เขียนตามเสียงพูดได้ เรียกว่า ฮุนมินจองอึม (ปัจจุบันคือฮันกึล) และประกาศใช้ในปี "
                "ค.ศ. 1446\n\n"
                "นอกจากฮันกึลแล้ว รัชสมัยของกษัตริย์เซจงยังก่อให้เกิดความก้าวหน้าอันน่าทึ่งในด้าน"
                "วิทยาศาสตร์ เกษตรกรรม และการทหาร นาฬิกาแดด \"อังบูอิลกู\" นาฬิกาน้ำ \"จากยองนู\" "
                "และเครื่องวัดปริมาณน้ำฝนมาตรฐานเครื่องแรกของโลก \"ชึกอูกี\" ล้วนถูกประดิษฐ์ขึ้นใน"
                "ยุคนี้ ส่วนใหญ่โดยสามัญชนผู้มีความสามารถอย่างช่างจังยองซิล ผู้ที่กษัตริย์เซจงทรง"
                "ส่งเสริมโดยไม่คำนึงถึงชนชั้น\n\n"
                "จนถึงทุกวันนี้ วันฮันกึล (9 ตุลาคม) ยังคงเป็นวันเฉลิมฉลองการประดิษฐ์อักษรฮันกึล"
                "ของพระองค์ พระบรมสาทิสลักษณ์ปรากฏอยู่บนธนบัตร 10,000 วอน และมีพระบรมรูป"
                "ประดิษฐานอยู่ที่จัตุรัสควังฮวามุนในกรุงโซล"
            ),
            "vi": (
                "Vua Sejong (1397–1450), vị vua thứ tư của triều đại Joseon, là một trong "
                "những nhân vật được tôn kính nhất trong lịch sử Hàn Quốc. Vào thời đó, dân "
                "thường hầu như không có cách nào thực sự để đọc và viết, vì muốn biết chữ "
                "phải mất nhiều năm học chữ Hán. Mong muốn có một loại chữ viết \"dễ học và dễ "
                "dùng hằng ngày cho dân\", vua Sejong cùng các học giả đã sáng tạo ra Huấn Dân "
                "Chính Âm — chính là chữ Hangul ngày nay — một hệ chữ biểu âm, và ban hành vào "
                "năm 1446.\n\n"
                "Không chỉ có Hangul, thời trị vì của vua Sejong còn tạo ra những bước tiến "
                "vượt bậc về khoa học, nông nghiệp và quân sự: đồng hồ mặt trời (angbu-ilgu), "
                "đồng hồ nước (jagyeongnu), và máy đo lượng mưa tiêu chuẩn đầu tiên trên thế "
                "giới (cheugugi) đều được phát triển dưới triều đại của ông, phần nhiều do "
                "những thường dân tài năng như kỹ sư Jang Yeong-sil, người được vua Sejong "
                "trọng dụng bất kể xuất thân.\n\n"
                "Ngày nay, Ngày Hangul (9 tháng 10) vẫn là ngày kỷ niệm việc ông sáng tạo ra "
                "bảng chữ cái, chân dung ông xuất hiện trên tờ tiền 10.000 won, và có một bức "
                "tượng của ông đứng tại quảng trường Gwanghwamun ở Seoul."
            ),
        },
    },
    "yi_sunsin": {
        "order": 5,
        "free": False,
        "category": "figure",
        "title": {
            "ko": "이순신 장군", "en": "Admiral Yi Sun-sin",
            "ja": "李舜臣将軍", "zh": "李舜臣将军",
            "th": "พลเรือเอกยีซุนชิน", "vi": "Đô đốc Yi Sun-sin",
        },
        "summary": {
            "ko": "임진왜란에서 거북선으로 조선 수군을 이끈 명장",
            "en": "The naval commander who used turtle ships to defend Korea",
            "ja": "亀甲船で朝鮮を守った名将",
            "zh": "用龟船守卫朝鲜的名将",
            "th": "แม่ทัพเรือผู้ใช้เรือเต่าปกป้องเกาหลี",
            "vi": "Vị đô đốc dùng tàu rùa để bảo vệ Joseon",
        },
        "text": {
            "ko": (
                "이순신(1545~1598)은 조선 중기의 무신으로, 1592년 임진왜란이 일어나자 "
                "조선 수군을 이끌고 연전연승을 거둔 명장이에요. 특히 철갑을 "
                "두르고 지붕에 칼과 송곳을 꽂아 적선이 배 위로 오르지 못하게 만든 거북선을 "
                "실전에 활용한 것으로 유명해요.\n\n"
                "가장 유명한 전투는 1597년 명량해전이에요. 겨우 배 12척으로 적 "
                "함대 133척을 상대해야 했던 절체절명의 상황에서, 이순신은 전투를 앞두고 "
                "병사들에게 \"살고자 하면 죽을 것이고, 죽고자 하면 살 것이다\"(필생즉사 "
                "필사즉생)라며 결의를 다졌고, 좁은 물목의 빠른 물살을 이용한 전술로 대승을 "
                "거두었어요. 이때 조정에 올린 \"신에게는 아직 열두 척의 배가 있습니다\"라는 "
                "말은 오늘날까지도 어려움 앞에서 포기하지 않는 정신의 상징으로 자주 "
                "인용돼요.\n\n"
                "이순신은 마지막 전투인 노량해전에서 전사했지만, 그가 지켜낸 바다 덕분에 "
                "조선은 나라를 지킬 수 있었어요. 그의 일기인 《난중일기》는 오늘날까지 "
                "전해지며 유네스코 세계기록유산으로도 등재되어 있어요."
            ),
            "en": (
                "Yi Sun-sin (1545–1598) was a Joseon naval commander who led Korea's fleet "
                "to victory after victory when the Imjin War broke out in 1592. He is "
                "especially remembered for deploying the geobukseon (\"turtle ship\") — an "
                "armored warship with spikes on its roof that made it nearly impossible for "
                "enemy soldiers to board.\n\n"
                "His most famous victory came at the Battle of Myeongnyang in 1597, where "
                "he faced an enemy fleet of 133 warships with only 12 of his own. Before the "
                "battle, he rallied his troops with the words \"Those who seek to live shall "
                "die, and those who are willing to die shall live,\" then used the narrow "
                "strait's fierce currents to turn near-certain defeat into a stunning win. "
                "His report to the king around this time — \"I still have twelve ships\" — "
                "is still quoted today as a symbol of refusing to give up in the face of "
                "overwhelming odds.\n\n"
                "Yi was killed in his final battle at Noryang, but the waters he defended "
                "held, and Joseon survived the war. His wartime diary, the Nanjung Ilgi, "
                "survives to this day and is registered as a UNESCO Memory of the World."
            ),
            "ja": (
                "李舜臣(1545〜1598)は朝鮮中期の武将で、1592年に壬辰倭乱が起こると朝鮮"
                "水軍を率いて連戦連勝を収めた名将です。特に、鉄板で覆われ屋根に刀や錐を"
                "立てて敵兵が船に乗り込めないようにした亀甲船を実戦に投入したことで知ら"
                "れています。\n\n"
                "最も有名な戦いは1597年の鳴梁海戦です。わずか12隻の船で敵艦隊133隻に"
                "立ち向かわねばならない絶体絶命の状況で、李舜臣は戦いを前に兵士たちに"
                "「生きようとすれば死に、死のうとすれば生きる」(必生即死 必死即生)と"
                "語って決意を固めさせ、狭い海峡の速い潮流を利用した戦術で大勝を収めまし"
                "た。この頃、朝廷に送った「私にはまだ十二隻の船があります」という言葉"
                "は、今日でも困難に屈しない精神の象徴として引用されます。\n\n"
                "李舜臣は最後の戦いとなった露梁海戦で戦死しましたが、彼が守り抜いた海の"
                "おかげで朝鮮は国を守ることができました。彼の陣中日記『乱中日記』は今日"
                "まで伝わり、ユネスコ世界記憶遺産にも登録されています。"
            ),
            "zh": (
                "李舜臣(1545~1598)是朝鲜中期的武将,1592年壬辰倭乱爆发后,他率领朝鲜"
                "水军接连取胜,成为一代名将。他尤以在实战中运用龟船而闻名——这是一种"
                "覆盖铁甲、船顶插满刀锥的战船,使敌兵几乎无法攀上船身。\n\n"
                "他最著名的一战是1597年的鸣梁海战。当时他只有12艘战船,却要迎战133艘"
                "敌舰,情势岌岌可危。战前,他用\"求生者必死,求死者必生\"这句话激励将"
                "士,随后利用狭窄海峡湍急的水流,将几乎必败的局面扭转为惊人的大胜。当时"
                "他上呈朝廷的那句\"臣尚有十二只船\"至今仍被人们引用,象征着面对绝境也"
                "绝不放弃的精神。\n\n"
                "李舜臣在最后一战露梁海战中壮烈牺牲,但正因他守住的这片海域,朝鲜才得以"
                "保全国土。他的战时日记《乱中日记》流传至今,并被列入联合国教科文组织"
                "世界记忆名录。"
            ),
            "th": (
                "อีซุนชิน (ค.ศ. 1545-1598) เป็นแม่ทัพเรือแห่งราชวงศ์โชซอน ผู้นำกองเรือ"
                "เกาหลีได้รับชัยชนะครั้งแล้วครั้งเล่าเมื่อสงครามอิมจินปะทุขึ้นในปี ค.ศ. "
                "1592 ท่านเป็นที่จดจำเป็นพิเศษจากการใช้ \"เรือเต่า\" (กอบุกซอน) เรือรบ"
                "หุ้มเกราะที่มีหนามแหลมติดอยู่บนหลังคา ทำให้ทหารข้าศึกแทบไม่สามารถปีน"
                "ขึ้นเรือได้เลย\n\n"
                "ชัยชนะที่โด่งดังที่สุดของท่านเกิดขึ้นในยุทธการเมียงนยางในปี ค.ศ. 1597 "
                "ซึ่งท่านต้องเผชิญกับกองเรือข้าศึกถึง 133 ลำ ด้วยเรือของตนเองเพียง 12 ลำ "
                "ก่อนการรบ ท่านปลุกใจทหารด้วยคำพูดว่า \"ผู้ที่แสวงหาชีวิตจะตาย ส่วนผู้ที่"
                "พร้อมตายจะมีชีวิตรอด\" จากนั้นใช้กระแสน้ำเชี่ยวกรากในช่องแคบแคบๆ พลิก"
                "สถานการณ์ที่แทบจะพ่ายแพ้แน่นอนให้กลายเป็นชัยชนะอันน่าทึ่ง คำกราบทูลต่อ"
                "กษัตริย์ในช่วงเวลานั้นที่ว่า \"ข้าพระองค์ยังมีเรืออยู่สิบสองลำ\" ยังคงถูก"
                "ยกมาอ้างอิงจนถึงทุกวันนี้ในฐานะสัญลักษณ์ของการไม่ยอมแพ้แม้เผชิญโอกาส"
                "รอดริบหรี่\n\n"
                "อีซุนชินเสียชีวิตในสมรภูมิสุดท้ายที่ยุทธการโนรยาง แต่ผืนน้ำที่ท่านปกป้อง"
                "ไว้ได้ยังคงมั่นคง และโชซอนก็รอดพ้นจากสงครามมาได้ บันทึกประจำวันในช่วง"
                "สงครามของท่าน \"นันจุงอิลกี\" ยังคงหลงเหลือมาจนถึงปัจจุบัน และได้รับการ"
                "ขึ้นทะเบียนเป็นความทรงจำแห่งโลกของยูเนสโก"
            ),
            "vi": (
                "Yi Sun-sin (1545–1598) là một vị chỉ huy hải quân của Joseon, người đã "
                "dẫn dắt hạm đội Hàn Quốc giành hết thắng lợi này đến thắng lợi khác khi "
                "Chiến tranh Nhâm Thìn bùng nổ năm 1592. Ông đặc biệt được nhớ đến vì đã "
                "sử dụng geobukseon (\"tàu rùa\") — một chiến thuyền bọc thép với gai "
                "nhọn trên nóc khiến quân địch gần như không thể trèo lên được.\n\n"
                "Chiến thắng nổi tiếng nhất của ông diễn ra tại trận Myeongnyang năm "
                "1597, khi ông phải đối đầu với hạm đội địch gồm 133 chiến thuyền chỉ "
                "với 12 chiếc của mình. Trước trận đánh, ông đã hiệu triệu quân sĩ bằng "
                "câu nói \"Kẻ tìm cách sống sẽ chết, kẻ sẵn sàng chết sẽ sống,\" rồi lợi "
                "dụng dòng nước chảy xiết của eo biển hẹp để biến một thất bại gần như "
                "chắc chắn thành chiến thắng ngoạn mục. Lời tấu lên vua vào thời điểm đó "
                "— \"Thần vẫn còn mười hai chiến thuyền\" — đến nay vẫn thường được trích "
                "dẫn như biểu tượng của tinh thần không bao giờ từ bỏ trước nghịch cảnh "
                "áp đảo.\n\n"
                "Yi Sun-sin đã hy sinh trong trận đánh cuối cùng tại Noryang, nhưng vùng "
                "biển mà ông bảo vệ vẫn đứng vững, và Joseon đã sống sót qua cuộc chiến. "
                "Cuốn nhật ký thời chiến của ông, Nanjung Ilgi, còn lưu truyền đến ngày "
                "nay và đã được UNESCO công nhận là Di sản Tư liệu Ký ức Thế giới."
            ),
        },
    },
    "aegukga": {
        "order": 6,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "애국가",
            "en": "Aegukga (The National Anthem)",
            "ja": "愛国歌(韓国国歌)",
            "zh": "爱国歌(韩国国歌)",
            "th": "แอกุกกา (เพลงชาติเกาหลี)",
            "vi": "Aegukga (Quốc ca Hàn Quốc)",
        },
        "summary": {
            "ko": "동해물과 백두산이 마르고 닳도록 — 한국인의 마음을 담은 노래",
            "en": "Korea's anthem, sung with pride from schoolyards to Olympic podiums",
            "ja": "校庭からオリンピックの表彰台まで、誇りと共に歌われる韓国の国歌",
            "zh": "从校园到奥运领奖台,韩国人骄傲传唱的国歌",
            "th": "เพลงชาติเกาหลีที่ขับร้องด้วยความภาคภูมิใจตั้งแต่สนามโรงเรียนไปจนถึง"
            "โพเดียมโอลิมปิก",
            "vi": "Quốc ca Hàn Quốc, được hát vang đầy tự hào từ sân trường đến bục "
            "vinh quang Olympic",
        },
        "text": {
            "ko": (
                "애국가는 한국의 국가로, \"동해물과 백두산이 마르고 닳도록 하느님이 "
                "보우하사 우리나라 만세\"로 시작해요. 100년 가까이 한국인과 함께해 "
                "온 노래로, 지금의 가사와 곡조 모두 오랜 시간에 걸쳐 자리 잡았어요.\n\n"
                "가사에 나오는 동해와 백두산, 무궁화는 실제 지명이자 꽃 이름이면서 "
                "동시에 한국인의 마음속 고향을 상징해요. 4절 후렴 \"무궁화 삼천리 "
                "화려강산 대한사람 대한으로 길이 보전하세\"에는 나라가 오래도록 "
                "평안하길 바라는 마음이 담겨 있어요.\n\n"
                "학교 조회나 국경일 기념식뿐 아니라, 축구·야구 같은 국제 경기가 "
                "시작되기 전에도 늘 애국가가 울려 퍼져요. 자국 선수단이 나서는 경기 "
                "전에 국가를 연주하는 건 전 세계 공통의 관례지만, 한국인에게는 그 몇 "
                "초가 유난히 뭉클한 순간이에요 — 응원하는 마음과 나라에 대한 자부심이 "
                "함께 차오르는 순간이거든요.\n\n"
                "그래서 외국인 방문객이 이 노래를 배워서 함께 불러준다면, 그건 절대 "
                "이상하거나 나서는 행동이 아니에요. 오히려 한국 사람들은 그 모습에서 "
                "단순한 예의를 넘어 자신들의 역사와 정체성을 진심으로 존중받았다고 "
                "느껴요. 마치 우리가 다른 나라에 가서 그 나라 국가를 한 소절이라도 "
                "따라 부르면 현지인들이 뭉클해하는 것과 같은 마음이에요. 국가를 함께 "
                "부르는 건 언어를 배우는 것과는 또 다른, 마음으로 건네는 인사예요."
            ),
            "en": (
                "Aegukga (\"The Patriotic Song\") is Korea's national anthem, opening "
                "with the line \"Until that day when Baekdu Mountain is worn away and "
                "the East Sea's waters run dry, God protect and preserve our country.\" "
                "It's been part of Korean life for nearly a century, its words and "
                "melody both settling into their current form over many decades, sung "
                "at every school assembly and national holiday.\n\n"
                "The East Sea, Baekdu Mountain, and the mugunghwa (rose of Sharon) named "
                "in the lyrics are real places and a real flower, but they also stand in "
                "for something more — the homeland every Korean carries in their heart. "
                "The final refrain, \"Let the mugunghwa bloom across three thousand ri of "
                "splendid rivers and mountains, may the Korean people prosper forever,\" "
                "is simply a wish for lasting peace.\n\n"
                "Aegukga is played not only at school assemblies and national holidays, "
                "but before nearly every international match Korea's national teams "
                "play — football, baseball, and beyond. Playing a national anthem before "
                "a match is standard practice worldwide, but for Koreans, those few "
                "seconds carry extra weight, a swell of pride and support for the team "
                "about to compete.\n\n"
                "So if a foreign visitor learns this song and sings along, it's never "
                "seen as strange or out of place. Koreans feel it as something beyond "
                "politeness — their history and identity being genuinely respected. It's "
                "the same feeling you'd get traveling abroad and hearing a local hum "
                "along to your own country's anthem. Singing a country's anthem together "
                "is a different kind of greeting than learning its language: it's a "
                "greeting made with the heart."
            ),
            "ja": (
                "愛国歌は韓国の国歌で、「東海の水と白頭山が乾いてすり減るまで、神様が"
                "守り給え、我が国万歳」という一節から始まります。100年近く韓国人と共に"
                "あり続けた歌で、今の歌詞と旋律はどちらも長い時間をかけて定着しました。"
                "学校の朝礼や国の記念式典でも必ず歌われます。\n\n"
                "歌詞に登場する東海と白頭山、そしてムクゲ(無窮花)は、実際の地名や花の"
                "名前であると同時に、韓国人の心の中の故郷を象徴しています。締めくくりの"
                "一節「ムクゲが三千里の美しい山河に咲き誇り、大韓の人々よ大韓として永遠"
                "に栄えあれ」には、国が末永く平安であってほしいという願いが込められて"
                "います。\n\n"
                "学校の朝礼や国の記念日だけでなく、サッカーや野球など国際試合が始まる前"
                "にも愛国歌は必ず流れます。自国代表が出場する試合前に国歌を演奏するのは"
                "世界共通の慣習ですが、韓国人にとってその数秒間は格別に胸に迫る瞬間です "
                "— 応援する気持ちと国への誇りが同時にこみ上げてくるからです。\n\n"
                "だからこそ、外国人の訪問者がこの歌を覚えて一緒に歌ってくれても、それは"
                "決して奇妙なことでも出しゃばった行動でもありません。むしろ韓国人はその"
                "姿に、単なる礼儀を超えて自分たちの歴史とアイデンティティを心から尊重し"
                "てもらえたと感じます。ちょうど私たちが他国を訪れてその国の国歌を一節でも"
                "口ずさむと、現地の人々が胸を熱くするのと同じ気持ちです。国歌を共に歌う"
                "ことは、言葉を学ぶこととはまた違う、心で交わす挨拶なのです。"
            ),
            "zh": (
                "爱国歌是韩国的国歌,开篇一句是\"东海水与白头山,直到干涸磨损,上天"
                "保佑我们的国家万岁\"。这首歌陪伴韩国人已近百年,如今的歌词和旋律都是"
                "经过漫长岁月才最终定型的,学校的朝会和国家纪念仪式上都会唱起它。\n\n"
                "歌词中出现的东海、白头山和无穷花(木槿花),既是真实的地名和花名,也"
                "象征着每个韩国人心中的故乡。结尾的副歌\"愿无穷花开满三千里锦绣河山,"
                "大韩民族永远繁荣昌盛\"寄托着希望国家长治久安的心愿。\n\n"
                "爱国歌不仅在学校朝会和国家纪念日上唱响,在足球、棒球等国际比赛开始前"
                "也一定会响起。在本国代表队出场的比赛前演奏国歌是全世界通行的惯例,但"
                "对韩国人来说,那短短几秒钟格外令人动容——那是支持的心情与对国家的"
                "自豪感一同涌上心头的瞬间。\n\n"
                "所以,如果外国游客学会这首歌并一起唱,这绝不会显得奇怪或冒昧。相反,"
                "韩国人会从中感受到,自己的历史与身份认同得到了发自内心的尊重,而不"
                "仅仅是礼貌。这就像我们去到别的国家,哪怕只跟着哼唱一句当地国歌,也会"
                "让当地人为之动容一样。一起唱国歌,是与学习语言不同的、发自内心的问候"
                "方式。"
            ),
            "th": (
                "แอกุกกาเป็นเพลงชาติของเกาหลี ขึ้นต้นด้วยท่อนที่ว่า \"จนกว่าน้ำทะเล"
                "ตะวันออกและภูเขาแพ็กตูจะเหือดแห้งสึกกร่อน ขอพระเจ้าปกป้องและรักษา"
                "ประเทศของเรา\" เพลงนี้อยู่เคียงข้างชาวเกาหลีมาเกือบร้อยปี ทั้งเนื้อร้อง"
                "และทำนองในปัจจุบันต่างค่อยๆ ลงตัวผ่านกาลเวลาอันยาวนาน และถูกขับร้องใน"
                "ทุกการเข้าแถวที่โรงเรียนและพิธีเฉลิมฉลองวันชาติ\n\n"
                "ทะเลตะวันออก ภูเขาแพ็กตู และดอกมูกุงฮวา (กุหลาบพันปี) ที่ปรากฏในเนื้อ"
                "เพลง เป็นทั้งสถานที่จริงและชื่อดอกไม้จริง แต่ในขณะเดียวกันก็เป็น"
                "สัญลักษณ์แทนบ้านเกิดที่อยู่ในใจของชาวเกาหลีทุกคน ท่อนร้องรับสุดท้ายที่"
                "ว่า \"ขอให้ดอกมูกุงฮวาบานสะพรั่งไปทั่วผืนแผ่นดินอันงดงามสามพันรี ขอให้"
                "ชาวเกาหลีเจริญรุ่งเรืองตลอดไป\" คือคำอธิษฐานเพื่อสันติสุขที่ยั่งยืนของ"
                "ประเทศ\n\n"
                "แอกุกกาไม่ได้บรรเลงเฉพาะในการเข้าแถวที่โรงเรียนหรือวันหยุดประจำชาติ"
                "เท่านั้น แต่ยังบรรเลงก่อนการแข่งขันกีฬาระดับนานาชาติเกือบทุกครั้งที่ทีม"
                "ชาติเกาหลีลงแข่ง ไม่ว่าจะเป็นฟุตบอล เบสบอล หรือกีฬาอื่นๆ การบรรเลงเพลง"
                "ชาติก่อนการแข่งขันเป็นธรรมเนียมสากลทั่วโลก แต่สำหรับชาวเกาหลีแล้ว ไม่กี่"
                "วินาทีนั้นมีความหมายพิเศษ เป็นช่วงเวลาที่ความรู้สึกเชียร์และความภาคภูมิใจ"
                "ในชาติหลั่งไหลขึ้นมาพร้อมกัน\n\n"
                "ดังนั้น หากนักท่องเที่ยวต่างชาติเรียนรู้เพลงนี้และร้องตาม นั่นไม่ใช่เรื่อง"
                "แปลกหรือล้ำเส้นแต่อย่างใด ชาวเกาหลีกลับรู้สึกว่าสิ่งนั้นคือการให้เกียรติ"
                "ประวัติศาสตร์และอัตลักษณ์ของพวกเขาอย่างจริงใจ ยิ่งกว่าแค่มารยาททั่วไป "
                "เหมือนกับความรู้สึกที่เราไปต่างประเทศแล้วได้ยินคนท้องถิ่นฮัมเพลงชาติของ"
                "ประเทศเราตามไปด้วย การร้องเพลงชาติร่วมกันเป็นการทักทายอีกแบบหนึ่งที่"
                "ต่างจากการเรียนภาษา นั่นคือคำทักทายที่ส่งถึงกันด้วยหัวใจ"
            ),
            "vi": (
                "Aegukga (\"Bài ca yêu nước\") là quốc ca của Hàn Quốc, mở đầu bằng câu "
                "\"Cho đến ngày núi Baekdu bị bào mòn và nước Biển Đông cạn khô, xin Trời "
                "bảo vệ và gìn giữ đất nước chúng ta.\" Bài hát đã đồng hành cùng người "
                "Hàn gần một thế kỷ, cả lời lẫn giai điệu đều dần định hình qua nhiều "
                "thập kỷ, và được hát ở mọi buổi chào cờ trường học lẫn lễ kỷ niệm quốc "
                "gia.\n\n"
                "Biển Đông, núi Baekdu và hoa mugunghwa (hoa dâm bụt) xuất hiện trong lời "
                "bài hát là những địa danh và loài hoa có thật, nhưng đồng thời cũng "
                "tượng trưng cho quê hương trong trái tim mỗi người Hàn Quốc. Điệp khúc "
                "cuối cùng — \"Nguyện hoa mugunghwa nở rộ khắp ba nghìn dặm núi sông tươi "
                "đẹp, nguyện dân tộc Hàn Quốc trường tồn thịnh vượng\" — đơn giản là lời "
                "cầu chúc cho hòa bình lâu dài.\n\n"
                "Aegukga không chỉ vang lên ở buổi chào cờ trường học hay ngày lễ quốc "
                "gia, mà còn được cử hành trước hầu hết mọi trận đấu quốc tế mà đội "
                "tuyển Hàn Quốc tham gia — bóng đá, bóng chày và nhiều môn khác. Việc cử "
                "quốc ca trước trận đấu là thông lệ chung trên toàn thế giới, nhưng với "
                "người Hàn, vài giây ngắn ngủi đó mang một trọng lượng đặc biệt — khoảnh "
                "khắc niềm tự hào và sự ủng hộ dành cho đội tuyển sắp thi đấu cùng dâng "
                "trào.\n\n"
                "Vì vậy, nếu một du khách nước ngoài học bài hát này và hát theo, điều đó "
                "không bao giờ bị coi là kỳ lạ hay lố bịch. Người Hàn Quốc cảm nhận đó là "
                "một điều gì đó vượt xa phép lịch sự thông thường — lịch sử và bản sắc "
                "của họ đang thực sự được tôn trọng. Đó cũng giống như cảm giác khi bạn "
                "đi du lịch nước ngoài và nghe người bản xứ khe khẽ hát theo quốc ca nước "
                "mình. Cùng hát quốc ca là một kiểu chào hỏi khác với việc học ngôn ngữ: "
                "đó là lời chào được gửi bằng cả trái tim."
            ),
        },
    },
    "arirang": {
        "order": 7,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "아리랑",
            "en": "Arirang",
            "ja": "アリラン",
            "zh": "阿里郎",
            "th": "อารีรัง",
            "vi": "Arirang",
        },
        "summary": {
            "ko": "한 맺힌 마음을 넘어 희망으로 — 한국인의 정(情)이 담긴 민요",
            "en": "Korea's best-loved folk song, carrying centuries of sorrow and resilience",
            "ja": "悲しみと生きる力が込められた、韓国で最も愛される民謡",
            "zh": "承载数百年悲伤与坚韧的韩国最受喜爱的民谣",
            "th": "เพลงพื้นบ้านที่คนเกาหลีรักมากที่สุด แฝงความเศร้าและความเข้มแข็งมา"
            "นานหลายศตวรรษ",
            "vi": "Bài dân ca được yêu thích nhất Hàn Quốc, mang trong mình nỗi buồn "
            "và sức mạnh vượt qua nghịch cảnh qua hàng thế kỷ",
        },
        "text": {
            "ko": (
                "아리랑은 \"아리랑 아리랑 아라리요, 아리랑 고개로 넘어간다\"로 시작하는 "
                "한국의 대표 민요예요. 최소 수백 년간 입에서 입으로 전해져 왔고, "
                "지역마다 가락과 사설이 조금씩 달라 정선아리랑·진도아리랑·밀양아리랑 "
                "등 수십 가지 버전이 있어요. 2012년에는 유네스코 인류무형문화유산으로 "
                "등재되기도 했어요.\n\n"
                "'아리랑'이라는 말 자체의 어원에는 여러 가설이 있는데, 그중 가장 유력한 "
                "건 '아리다'에서 왔다는 설이에요. 다른 아리랑 가사 중에 \"나를 버리고 "
                "가시는 님은 십리도 못 가서 발병난다\"는 구절이 있는데, 떠나는 임을 "
                "원망 아닌 원망으로 붙잡으면서 '사랑 때문에 마음이 아리고 쓰리다'는 "
                "노래 전체의 주제와 이 어원이 정확히 통해요. 게다가 한국어에서 "
                "의성어·의태어가 동사(용언)에서 소리나 느낌을 따 만들어지는 방식과도 "
                "똑같아서, 언어학적으로도 가장 자연스러운 설명으로 꼽혀요.\n\n"
                "가사 속 \"아리랑 고개\"를 넘는 이야기는 사랑하는 사람과의 이별, 고된 "
                "삶, 그리고 그걸 견뎌내는 마음을 은유해요. 한국인들은 이 노래에 담긴 "
                "슬픔과 그리움, 그리고 그걸 넘어서려는 힘을 한 단어로 \"한(恨)\"이라고 "
                "불러요 — 슬프기만 한 게 아니라 그 슬픔을 삭이고 살아내는 마음이에요.\n\n"
                "그만큼 오래, 그만큼 널리 사랑받아 온 노래라서 지금도 남북한이 함께 "
                "국제 경기에 나설 때 공동응원가로 쓰이기도 해요. 아리랑을 안다는 건 "
                "한국인의 슬픔과 회복력을 동시에 이해한다는 뜻이에요."
            ),
            "en": (
                "Arirang is Korea's best-known folk song, opening with the refrain "
                "\"Arirang, arirang, arariyo — I'm crossing over Arirang Pass.\" It has "
                "been passed down by word of mouth for at least several centuries, taking "
                "on dozens of regional forms — Jeongseon Arirang, Jindo Arirang, Miryang "
                "Arirang, and more. In 2012, it was inscribed on UNESCO's Representative "
                "List of the Intangible Cultural Heritage of Humanity.\n\n"
                "The word \"Arirang\" itself has a few competing theories about where it "
                "came from, and the most widely accepted one traces it to arida (아리다) "
                "— the Korean word for a stinging, aching pain. One well-known Arirang "
                "verse goes, \"The one who abandons me and leaves won't make it four "
                "kilometers before their feet give out\" — a not-quite-a-curse aimed at a "
                "departing lover — and that lines up perfectly with the song's real "
                "theme: a heart that aches and stings from love. It also matches, almost "
                "exactly, the way Korean forms its onomatopoeia and mimetic words — "
                "deriving a word for a sound or feeling straight from a verb stem — which "
                "is why linguists consider it the most natural explanation.\n\n"
                "The image of crossing \"Arirang Pass\" is a metaphor for parting from "
                "someone you love, for a hard life, and for the quiet strength it takes "
                "to endure it. Koreans have a single word for the sorrow and longing "
                "woven through this song — han (한) — which isn't just sadness, but the "
                "feeling of carrying that sadness and living on anyway.\n\n"
                "It's been loved for so long and so widely that, to this day, it's the "
                "song North and South Korea use as a joint anthem whenever their "
                "athletes compete together internationally. To know Arirang is to "
                "understand something true about both Korean sorrow and Korean "
                "resilience."
            ),
            "ja": (
                "アリランは「アリラン アリラン アラリヨ、アリラン峠を越えていく」から"
                "始まる韓国を代表する民謡です。少なくとも数百年にわたり口伝えで受け"
                "継がれてきた歌で、地方によって旋律や歌詞が少しずつ異なり、旌善アリラ"
                "ン・珍島アリラン・密陽アリランなど数十種類のバリエーションがありま"
                "す。2012年にはユネスコ人類無形文化遺産にも登録されました。\n\n"
                "「アリラン」という言葉の語源には複数の説がありますが、最も有力なのは"
                "「아리다(アリダ、ヒリヒリ痛む)」から来たという説です。別のアリラン"
                "の歌詞に「私を捨てて行く人は十里も行かずに足が痛む」という一節があ"
                "り、去っていく恋人を恨みとも呼べない恨みで引き留めるこの内容は、"
                "「恋のせいで心がヒリヒリと痛む」という歌全体のテーマとぴったり一致し"
                "ます。しかも、韓国語で擬声語・擬態語が動詞の語幹から音や感覚をそのま"
                "ま取って作られる仕組みとも一致するため、言語学的にも最も自然な説明と"
                "されています。\n\n"
                "「アリラン峠」を越えるという歌詞の情景は、愛する人との別れ、苦しい人"
                "生、そしてそれに耐え抜く心を比喩しています。韓国人はこの歌に込められ"
                "た悲しみと恋しさ、そしてそれを乗り越えようとする力を一言で「恨(ハ"
                "ン)」と呼びます — ただ悲しいだけでなく、その悲しみを飲み込みながら"
                "生きていく心のことです。\n\n"
                "それほど長く、それほど広く愛されてきた歌だからこそ、今でも南北朝鮮が"
                "国際大会に共に出場する際の共同応援歌として使われています。アリランを"
                "知るということは、韓国人の悲しみと、それを乗り越える力の両方を理解す"
                "るということなのです。"
            ),
            "zh": (
                "阿里郎是韩国最具代表性的民谣,以\"阿里郎、阿里郎、阿拉里哟,翻过"
                "阿里郎岭\"开篇。它至少经过数百年的口耳相传,各地区的旋律和歌词略有"
                "不同,形成了旌善阿里郎、珍岛阿里郎、密阳阿里郎等数十种版本。2012年,"
                "阿里郎被列入联合国教科文组织人类非物质文化遗产代表作名录。\n\n"
                "关于\"阿里郎\"一词的语源有多种说法,其中最有力的一种认为它来自"
                "\"아리다\"(意为刺痛、酸痛)。另一段阿里郎歌词写道:\"抛下我离去的"
                "人,走不到十里路脚就会疼\",这种对离去恋人半是埋怨半是不舍的心情,"
                "恰好与整首歌\"因爱而心如刺痛\"的主题完全吻合。而且这也与韩语中拟"
                "声词、拟态词多由动词词根直接衍生出声音或感觉的构词方式高度一致,因此"
                "在语言学上也被认为是最自然的解释。\n\n"
                "歌词中\"翻过阿里郎岭\"的意象,隐喻着与所爱之人的离别、艰辛的人生,"
                "以及默默承受这一切所需要的坚韧。韩国人用一个词来概括这首歌里交织的"
                "悲伤与思念,以及超越它们的力量——那就是\"恨(한)\"——它不仅仅是"
                "悲伤,更是背负着悲伤继续活下去的心境。\n\n"
                "正因为这首歌被喜爱得如此之久、如此之广,如今南北韩运动员共同出征"
                "国际赛事时,依然会用它作为共同的助威歌曲。懂得阿里郎,就意味着同时"
                "理解了韩国人的悲伤与那份不屈的韧性。"
            ),
            "th": (
                "อารีรังเป็นเพลงพื้นบ้านที่โด่งดังที่สุดของเกาหลี ขึ้นต้นด้วยท่อนร้องว่า "
                "\"อารีรัง อารีรัง อารารีโย อารีรังโกเกโร นอมออกันดา\" (ข้ามช่องเขา"
                "อารีรังไป) เพลงนี้ถูกถ่ายทอดแบบปากต่อปากมาอย่างน้อยหลายศตวรรษ และมี"
                "รูปแบบตามภูมิภาคหลายสิบแบบ เช่น อารีรังจองซอน อารีรังจินโด อารีรัง"
                "มีรยาง ในปี ค.ศ. 2012 เพลงนี้ได้รับการขึ้นทะเบียนเป็นตัวแทนมรดกทาง"
                "วัฒนธรรมที่จับต้องไม่ได้ของมนุษยชาติโดยยูเนสโก\n\n"
                "ที่มาของคำว่า \"อารีรัง\" มีหลายทฤษฎี แต่ทฤษฎีที่ได้รับการยอมรับมากที่สุด"
                "คือมาจากคำว่า \"อาริดา\" ซึ่งแปลว่าความเจ็บปวดแสบร้อน ในเนื้อเพลงอารีรัง"
                "อีกท่อนหนึ่งมีวรรคที่ว่า \"คนที่ทิ้งฉันไปจะเดินไม่ถึงสิบลี้เท้าก็จะเจ็บ\" "
                "ซึ่งเป็นการตัดพ้อคนรักที่จากไปแบบไม่ใช่การแช่ง และสอดคล้องพอดีกับธีม"
                "หลักของทั้งเพลงคือ \"หัวใจที่แสบร้อนเพราะความรัก\" นอกจากนี้ยังตรงกับ"
                "วิธีที่ภาษาเกาหลีสร้างคำเลียนเสียงและคำเลียนท่าทางจากรากคำกริยาโดยตรง "
                "จึงถือเป็นคำอธิบายที่เป็นธรรมชาติที่สุดในทางภาษาศาสตร์\n\n"
                "ภาพของการ \"ข้ามช่องเขาอารีรัง\" ในเนื้อเพลงเป็นอุปมาถึงการพลัดพราก"
                "จากคนที่รัก ชีวิตที่ยากลำบาก และความเข้มแข็งเงียบๆ ที่ต้องใช้เพื่อยืนหยัด"
                "ผ่านมันไปให้ได้ ชาวเกาหลีมีคำคำเดียวที่ใช้เรียกความเศร้าและความคิดถึงที่"
                "ถักทออยู่ในเพลงนี้ พร้อมทั้งพลังที่จะก้าวข้ามมันไป นั่นคือคำว่า \"ฮัน "
                "(恨)\" ซึ่งไม่ใช่แค่ความเศร้า แต่คือความรู้สึกของการแบกความเศร้านั้นไว้"
                "แล้วยังใช้ชีวิตต่อไป\n\n"
                "เพราะเป็นเพลงที่ได้รับความรักมายาวนานและแพร่หลายขนาดนี้ จนถึงทุกวันนี้"
                "ยังคงถูกใช้เป็นเพลงเชียร์ร่วมเมื่อนักกีฬาเกาหลีเหนือและเกาหลีใต้ลงแข่งขัน"
                "ระดับนานาชาติร่วมกัน การรู้จักอารีรังจึงหมายถึงการเข้าใจทั้งความเศร้าและ"
                "พลังในการก้าวข้ามผ่านของชาวเกาหลีไปพร้อมกัน"
            ),
            "vi": (
                "Arirang là bài dân ca nổi tiếng nhất Hàn Quốc, mở đầu bằng điệp khúc "
                "\"Arirang, arirang, arariyo — tôi đang vượt qua đèo Arirang.\" Bài hát "
                "đã được truyền miệng qua ít nhất vài thế kỷ, hình thành hàng chục biến "
                "thể theo vùng miền như Arirang Jeongseon, Arirang Jindo, Arirang "
                "Miryang. Năm 2012, bài hát được UNESCO công nhận là Di sản Văn hóa "
                "Phi vật thể Đại diện của Nhân loại.\n\n"
                "Bản thân từ \"Arirang\" có vài giả thuyết về nguồn gốc, và giả thuyết "
                "được chấp nhận rộng rãi nhất cho rằng nó bắt nguồn từ \"arida\" — từ "
                "tiếng Hàn chỉ một cơn đau nhói, xót xa. Một câu ca dao Arirang khác "
                "viết: \"Người bỏ tôi ra đi sẽ chưa đi được mười dặm thì chân đã đau,\" "
                "một lời trách móc nửa vời dành cho người tình rời bỏ — và điều đó khớp "
                "hoàn hảo với chủ đề thực sự của bài hát: một trái tim đau nhói vì tình "
                "yêu. Nó cũng gần như trùng khớp với cách tiếng Hàn tạo ra các từ tượng "
                "thanh, tượng hình — lấy trực tiếp từ gốc động từ để diễn tả âm thanh "
                "hay cảm giác — đó là lý do các nhà ngôn ngữ học coi đây là lời giải "
                "thích tự nhiên nhất.\n\n"
                "Hình ảnh \"vượt qua đèo Arirang\" trong lời bài hát là ẩn dụ cho sự "
                "chia ly với người mình yêu, cho một cuộc đời gian truân, và cho sức "
                "mạnh thầm lặng để chịu đựng nó. Người Hàn Quốc có một từ duy nhất để "
                "gọi tên nỗi buồn và nỗi nhớ đan xen trong bài hát này, cùng với sức "
                "mạnh vượt qua chúng — đó là han (한) — không chỉ đơn thuần là nỗi "
                "buồn, mà là cảm giác mang theo nỗi buồn ấy và vẫn tiếp tục sống.\n\n"
                "Chính vì được yêu mến sâu sắc và rộng rãi như vậy suốt bao năm, cho "
                "đến ngày nay đây vẫn là bài hát mà Triều Tiên và Hàn Quốc cùng dùng "
                "làm bài ca cổ vũ chung mỗi khi vận động viên hai miền cùng thi đấu "
                "quốc tế. Hiểu Arirang nghĩa là hiểu được cả nỗi buồn lẫn sức mạnh vượt "
                "qua nghịch cảnh của người Hàn Quốc."
            ),
        },
    },
    "taekwondo_spirit": {
        "order": 8,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "태권도",
            "en": "Taekwondo",
            "ja": "テコンドー",
            "zh": "跆拳道",
            "th": "เทควันโด",
            "vi": "Taekwondo",
        },
        "summary": {
            "ko": "태풍같은 발차기, 바위같은 주먹 — 힘을 다스리는 다섯 가지 정신",
            "en": "Typhoon kicks, boulder fists — the five tenets behind Korea's martial art",
            "ja": "台風のような蹴り、岩のような拳 — 韓国の武道に込められた五つの精神",
            "zh": "台风般的踢腿,岩石般的拳头——韩国武术背后的五大精神",
            "th": "เตะดุจพายุไต้ฝุ่น หมัดหนักดุจก้อนหิน — ห้าจิตวิญญาณเบื้องหลังศิลปะ"
            "การต่อสู้ของเกาหลี",
            "vi": "Cú đá mạnh như bão, nắm đấm cứng như đá — năm tôn chỉ đằng sau "
            "võ thuật Hàn Quốc",
        },
        "text": {
            "ko": (
                "태권도(跆拳道)라는 이름 석 자에는 영혼을 깨우는 세 가지 몸짓이 "
                "담겨 있어요.\n\n"
                "태(跆) — 발. 원래 뜻은 \"밟고, 뛰고, 차다\"예요. 비유하면 태풍처럼 "
                "힘 있게 뛰어 차는 발이에요. 🌪️\n\n"
                "권(拳) — 주먹. 원래 뜻은 \"주먹으로 지르고 막다\"예요. 비유하면 "
                "바위처럼 단단하고 강한 주먹이에요. 🪨\n\n"
                "도(道) — 길. 원래 뜻은 \"인간의 길, 도리\"예요. 비유하면 인간이 "
                "가야 할 옳은 길이에요. 🛣️\n\n"
                "태풍 같은 발차기와 바위 같은 주먹이 눈에 띄지만, 태권도의 진짜 "
                "핵심은 그 힘을 함부로 쓰지 않고 다스려서 \"옳은 길\"로 가는 데 "
                "있어요. 그래서 도복을 입고 가장 먼저 배우는 건 발차기가 아니라 "
                "인사예요.\n\n"
                "태권도에는 다섯 가지 정신, 오대 정신이 있어요 — 예의(禮儀, 서로를 "
                "존중하는 태도), 염치(廉恥, 부끄러움을 아는 마음), 인내(忍耐, 힘든 "
                "순간을 견디는 힘), 극기(克己, 스스로를 다스리는 것), 그리고 "
                "백절불굴(百折不屈, 백 번 꺾여도 굽히지 않는 정신)이에요. 한국 아이들은 "
                "어린 시절 태권도장에서 발차기보다 이 다섯 가지를 먼저, 그리고 더 오래 "
                "배워요.\n\n"
                "2000년 시드니 올림픽에서 정식 종목이 된 뒤로 태권도는 전 세계 수천만 "
                "명이 수련하는 스포츠가 됐지만, 한국인에게는 여전히 몸으로 배우는 인성 "
                "교육이에요. 힘이 세지는 것보다, 그 힘을 언제 쓰지 않을지 아는 사람이 "
                "되는 것 — 그게 태권도가 가르치는 올바른 길이에요."
            ),
            "en": (
                "The three characters in the name Taekwondo (跆拳道) each carry a "
                "gesture meant to awaken something in the spirit.\n\n"
                "Tae (跆) — Foot. Literally, \"to stomp, jump, and kick.\" As metaphor, "
                "a leap and kick as powerful as a typhoon. 🌪️\n\n"
                "Kwon (拳) — Fist. Literally, \"a hand or fist used for striking and "
                "blocking.\" As metaphor, a fist as solid and unbreakable as a rock. 🪨\n\n"
                "Do (道) — Way. Literally, \"the path, way, or discipline of life.\" As "
                "metaphor, the righteous path that a human being should walk. 🛣️\n\n"
                "Typhoon-fast kicks and boulder-heavy punches are the most visible "
                "parts, but the real core of taekwondo is learning to control that power "
                "rather than unleash it carelessly, so it leads somewhere — down the "
                "righteous \"Way.\" That's why the very first thing anyone learns in a "
                "dobok (uniform) isn't a kick — it's how to bow.\n\n"
                "Taekwondo is built around five tenets: courtesy (respecting others), "
                "integrity (knowing right from wrong), perseverance (enduring hard "
                "moments), self-control (mastering yourself before anything else), and an "
                "indomitable spirit (refusing to give up no matter how many times you "
                "fall). Korean children who grow up training at a taekwondo gym learn "
                "these five things before — and for far longer than — they learn how to "
                "kick.\n\n"
                "Since becoming an official Olympic sport at the 2000 Sydney Games, "
                "taekwondo has grown into something tens of millions of people around the "
                "world now practice — but for Koreans, it's still character education "
                "taught through the body. Getting stronger was never really the goal; "
                "becoming someone who knows when *not* to use that strength is. That's "
                "the way taekwondo teaches."
            ),
            "ja": (
                "跆拳道(テコンドー)という名前を成す三つの漢字には、魂を目覚めさせる"
                "三つの動作が込められています。\n\n"
                "跆(テ) — 足。原義は「踏み、跳び、蹴る」。比喩すれば、台風のように"
                "力強く跳び蹴る足です。🌪️\n\n"
                "拳(クォン) — 拳。原義は「拳で突き、防ぐ」。比喩すれば、岩のように"
                "硬く強い拳です。🪨\n\n"
                "道(ト) — 道。原義は「人としての道、道理」。比喩すれば、人間が歩む"
                "べき正しい道です。🛣️\n\n"
                "台風のような蹴りと岩のような拳が目を引きますが、テコンドーの本当の"
                "核心は、その力をむやみに使わず制御して「正しい道」へ進むことにあり"
                "ます。だからこそ、道服を着て最初に習うのは蹴りではなく、お辞儀なの"
                "です。\n\n"
                "テコンドーには五つの精神、五大精神があります — 礼儀(礼儀、互いを"
                "尊重する態度)、廉恥(恥を知る心)、忍耐(つらい瞬間に耐える力)、"
                "克己(自分自身を律すること)、そして百折不屈(百回挫けても屈しない"
                "精神)です。韓国の子どもたちは、幼い頃から道場で蹴りよりもまずこの"
                "五つを、しかもより長い時間をかけて学びます。\n\n"
                "2000年シドニーオリンピックで正式種目となって以降、テコンドーは世界"
                "中で数千万人が修練するスポーツになりましたが、韓国人にとっては今も"
                "体で学ぶ人格教育です。強くなることよりも、その力をいつ使わないかを"
                "知る人になること — それがテコンドーが教える正しい道です。"
            ),
            "zh": (
                "跆拳道(跆拳道)这三个字里,各自蕴含着一种唤醒精神的动作。\n\n"
                "跆(踏)——脚。字面意思是\"踏、跳、踢\"。用比喻来说,就是像台风"
                "一样有力地跃起并踢出的脚。🌪️\n\n"
                "拳(拳)——拳头。字面意思是\"用拳出击、格挡\"。用比喻来说,就是像"
                "岩石一样坚硬有力的拳头。🪨\n\n"
                "道(道)——道路。字面意思是\"为人之道、道理\"。用比喻来说,就是人"
                "应当走的正道。🛣️\n\n"
                "台风般的踢腿和岩石般的拳头固然引人注目,但跆拳道真正的核心在于:"
                "懂得克制而非滥用这股力量,让它引向\"正道\"。这也是为什么穿上道服"
                "后,人们最先学到的不是踢腿,而是行礼。\n\n"
                "跆拳道有五种精神,即五大精神——礼仪(彼此尊重的态度)、廉耻(知耻"
                "之心)、忍耐(挺过艰难时刻的力量)、克己(约束自己)以及百折不屈"
                "(即便百次受挫也绝不屈服的精神)。韩国的孩子们从小在道馆里,学习"
                "这五种精神的时间往往比学踢腿更早、更久。\n\n"
                "自2000年悉尼奥运会成为正式比赛项目以来,跆拳道已成为全球数千万人"
                "练习的运动,但对韩国人来说,它依然是通过身体来完成的人格教育。变得"
                "强大从来不是真正的目的;懂得何时不去使用这份力量,才是——这正是"
                "跆拳道所教导的正道。"
            ),
            "th": (
                "อักษรสามตัวในชื่อ \"แทควันโด\" (跆拳道) แต่ละตัวแฝงท่วงท่าที่มุ่งปลุก"
                "จิตวิญญาณบางอย่างขึ้นมา\n\n"
                "แท (跆) — เท้า ความหมายตามตัวอักษรคือ \"เหยียบ กระโดด เตะ\" "
                "เปรียบเสมือนเท้าที่กระโดดเตะอย่างทรงพลังดุจพายุไต้ฝุ่น 🌪️\n\n"
                "กวอน (拳) — หมัด ความหมายตามตัวอักษรคือ \"ใช้หมัดชกและปัดป้อง\" "
                "เปรียบเสมือนหมัดที่แข็งแกร่งดุจก้อนหิน 🪨\n\n"
                "โด (道) — หนทาง ความหมายตามตัวอักษรคือ \"เส้นทางและหลักปฏิบัติของ"
                "มนุษย์\" เปรียบเสมือนหนทางอันถูกต้องที่มนุษย์ควรเดิน 🛣️\n\n"
                "การเตะที่ทรงพลังดุจพายุไต้ฝุ่นและหมัดที่หนักดุจก้อนหินคือสิ่งที่สะดุดตา"
                "ที่สุด แต่แก่นแท้ของเทควันโดอยู่ที่การควบคุมพลังนั้นไม่ให้ใช้อย่างไม่"
                "ยั้งคิด เพื่อนำไปสู่ \"หนทางที่ถูกต้อง\" นี่จึงเป็นเหตุผลที่สิ่งแรกที่ทุกคน"
                "เรียนรู้เมื่อสวมชุดโดโบก ไม่ใช่การเตะ แต่คือการโค้งคำนับ\n\n"
                "เทควันโดมีหลักคำสอนห้าประการ หรือโอแดจองชิน ได้แก่ มารยาท (ท่าทีที่"
                "เคารพซึ่งกันและกัน) ความละอาย (การรู้จักความอับอาย) ความอดทน "
                "(พลังในการอดทนต่อช่วงเวลาที่ยากลำบาก) การควบคุมตนเอง (การปกครอง"
                "ตนเอง) และความไม่ย่อท้อ (จิตวิญญาณที่ไม่ยอมแพ้แม้ล้มลงร้อยครั้ง) เด็ก"
                "เกาหลีที่เติบโตมาในโรงยิมเทควันโดจะเรียนรู้ห้าสิ่งนี้ก่อน และเป็นเวลานาน"
                "กว่าที่จะได้เรียนการเตะ\n\n"
                "นับตั้งแต่กลายเป็นกีฬาโอลิมปิกอย่างเป็นทางการในโอลิมปิกซิดนีย์ปี 2000 "
                "เทควันโดได้เติบโตกลายเป็นกีฬาที่คนหลายสิบล้านคนทั่วโลกฝึกฝน แต่สำหรับ"
                "ชาวเกาหลี มันยังคงเป็นการศึกษาด้านคุณธรรมที่สอนผ่านร่างกาย การแข็งแกร่ง"
                "ขึ้นไม่เคยเป็นเป้าหมายที่แท้จริง แต่การเป็นคนที่รู้ว่าเมื่อไหร่ไม่ควรใช้"
                "พลังนั้นต่างหากคือเป้าหมาย นั่นคือหนทางที่เทควันโดสอน"
            ),
            "vi": (
                "Ba chữ Hán trong cái tên Taekwondo (跆拳道) mỗi chữ đều mang một "
                "động tác nhằm đánh thức điều gì đó trong tâm hồn.\n\n"
                "Tae (跆) — Chân. Nghĩa đen là \"giẫm, nhảy, đá.\" Ẩn dụ là một cú "
                "nhảy và đá mạnh mẽ như một cơn bão. 🌪️\n\n"
                "Kwon (拳) — Nắm đấm. Nghĩa đen là \"dùng nắm đấm để đấm và đỡ.\" "
                "Ẩn dụ là một nắm đấm chắc và bất khả phá như đá tảng. 🪨\n\n"
                "Do (道) — Con đường. Nghĩa đen là \"con đường, đạo lý của đời "
                "người.\" Ẩn dụ là con đường chính nghĩa mà con người nên bước đi. "
                "🛣️\n\n"
                "Những cú đá nhanh như bão và những cú đấm nặng như tảng đá là phần "
                "dễ thấy nhất, nhưng cốt lõi thực sự của taekwondo là học cách kiểm "
                "soát sức mạnh đó thay vì tùy tiện tung ra, để nó dẫn tới \"con đường "
                "chính nghĩa.\" Đó là lý do điều đầu tiên ai cũng học khi mặc bộ "
                "dobok không phải là một cú đá — mà là cách cúi chào.\n\n"
                "Taekwondo được xây dựng trên năm tôn chỉ: lễ nghĩa (tôn trọng người "
                "khác), liêm sỉ (biết phân biệt đúng sai), nhẫn nại (chịu đựng những "
                "khoảnh khắc khó khăn), khắc kỷ (làm chủ bản thân trước tiên), và "
                "tinh thần bất khuất (không bao giờ từ bỏ dù ngã bao nhiêu lần). Trẻ "
                "em Hàn Quốc lớn lên tập luyện ở phòng tập taekwondo học năm điều "
                "này trước — và lâu hơn nhiều — so với việc học đá.\n\n"
                "Kể từ khi trở thành môn thi đấu chính thức tại Olympic Sydney năm "
                "2000, taekwondo đã phát triển thành môn võ được hàng chục triệu "
                "người trên toàn thế giới luyện tập — nhưng với người Hàn Quốc, đó "
                "vẫn là giáo dục nhân cách được dạy qua cơ thể. Trở nên mạnh mẽ hơn "
                "chưa bao giờ thực sự là mục tiêu; trở thành người biết khi nào "
                "*không* nên dùng sức mạnh đó mới là mục tiêu. Đó là con đường mà "
                "taekwondo dạy."
            ),
        },
    },
    "jindo_dog": {
        "order": 9,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "진돗개",
            "en": "The Jindo Dog",
            "ja": "珍島犬(チンドッケ)",
            "zh": "珍岛犬",
            "th": "สุนัขจินโด",
            "vi": "Chó Jindo",
        },
        "summary": {
            "ko": "한번 정한 주인은 끝까지 — 충성심으로 천연기념물이 된 한국 토종개",
            "en": "Once loyal, loyal for life — Korea's native dog breed and national treasure",
            "ja": "一度忠誠を誓えば一生変わらない — 韓国原産の天然記念物犬",
            "zh": "一旦忠诚,便终生不渝——韩国本土犬种、国家天然纪念物",
            "th": "ซื่อสัตย์ครั้งเดียว ซื่อสัตย์ตลอดชีวิต — สุนัขพันธุ์พื้นเมืองและ"
            "สมบัติชาติของเกาหลี",
            "vi": "Một khi đã trung thành thì trung thành suốt đời — giống chó "
            "bản địa và báu vật quốc gia của Hàn Quốc",
        },
        "text": {
            "ko": (
                "진돗개는 전라남도 진도에서 유래한 한국 토종 개예요. 영리하고 "
                "용맹하며, 무엇보다 한번 주인을 정하면 끝까지 따르는 충성심으로 "
                "유명해서 1962년 국가 천연기념물 53호로 지정되었어요.\n\n"
                "진돗개의 충성심을 보여주는 실화로 1993년 '돌아온 백구' 이야기가 "
                "유명해요. 진도에서 대전으로 팔려간 진돗개 백구는 새 주인 집에서 "
                "지내다 7개월 만에 탈출해, 300km가 넘는 거리를 걸어 원래 주인이 "
                "있는 진도까지 돌아왔어요. 그 사이 새끼를 낳았다는 이야기까지 "
                "더해지며 전국적인 화제가 됐고, 지금도 진도에는 백구를 기리는 "
                "동상이 남아 있어요.\n\n"
                "이렇게 한 주인만을 향한 마음이 유별나다 보니, 진돗개는 다른 "
                "사람에게는 쉽게 곁을 주지 않는 개로도 잘 알려져 있어요. 그래서 "
                "오늘날 한국에서 진돗개는 그저 귀여운 반려견을 넘어, 변치 않는 "
                "의리와 충성을 뜻하는 이름으로 통해요."
            ),
            "en": (
                "The Jindo dog is a native Korean breed originating from Jindo Island "
                "in South Jeolla Province. Intelligent and brave, it's best known for "
                "an intense loyalty to a single owner — devotion so strong that the "
                "breed was designated South Korea's Natural Monument No. 53 in 1962.\n\n"
                "The story that best captures this loyalty is the true tale of Baekgu, "
                "\"the dog who came home,\" from 1993. Sold from Jindo Island to a new "
                "owner nearly 300 kilometers away in Daejeon, Baekgu escaped seven "
                "months later and walked the entire way back to her original owner on "
                "Jindo — reportedly giving birth to a litter of puppies somewhere along "
                "the journey. The story became national news, and a statue honoring "
                "Baekgu still stands on Jindo Island today.\n\n"
                "That single-minded devotion also means Jindo dogs are famous for not "
                "warming up easily to anyone but their one owner. Because of stories "
                "like Baekgu's, the Jindo dog has come to mean something beyond just a "
                "beloved pet in Korea — it stands for loyalty that never wavers."
            ),
            "ja": (
                "珍島犬(チンドッケ)は全羅南道珍島に由来する韓国原産の犬種です。"
                "賢く勇敢で、何より一度主人を決めたら最後まで従う忠誠心で知られてお"
                "り、1962年に国家天然記念物第53号に指定されました。\n\n"
                "この忠誠心を最もよく表す話が、1993年の実話「帰ってきた白狗(ペッ"
                "ク)」の物語です。珍島から約300km離れた大田(テジョン)の新しい"
                "飼い主のもとへ売られていった珍島犬の白狗(ペック)は、7か月後に脱走"
                "し、元の飼い主がいる珍島まで歩いて帰りました — 途中で子犬を産んだ"
                "とも伝えられています。この話は全国的なニュースになり、今でも珍島に"
                "は白狗を称える銅像が立っています。\n\n"
                "こうして一途な忠誠心ゆえに、珍島犬は飼い主以外にはなかなか心を開か"
                "ない犬としても有名です。だからこそ、今日の韓国で珍島犬は単なる愛玩"
                "犬を超えて、決して揺らがない忠誠を意味する名前として通用しています。"
            ),
            "zh": (
                "珍岛犬是源自全罗南道珍岛的韩国本土犬种。它聪明勇敢,尤以对主人的"
                "忠诚著称——一旦认定主人便至死不渝,因此在1962年被指定为韩国国家"
                "天然纪念物第53号。\n\n"
                "最能体现这种忠诚的,是1993年那段名为\"归来的白狗(白求)\"的真实"
                "故事。白狗从珍岛被卖到近300公里外的大田,交给新主人,七个月后它"
                "逃了出来,一路走回珍岛原来的主人身边——据说途中还产下了一窝幼犬。"
                "这个故事成为全国性新闻,如今珍岛岛上仍立有一座纪念白狗的雕像。\n\n"
                "正因为这种专一的忠诚,珍岛犬也以不轻易亲近主人以外的人而闻名。也"
                "正因为有白狗这样的故事,如今在韩国,珍岛犬早已超越了单纯宠物的意"
                "义,成为矢志不渝忠诚的象征。"
            ),
            "th": (
                "สุนัขจินโดเป็นสุนัขพันธุ์พื้นเมืองของเกาหลีที่มีต้นกำเนิดจากเกาะจินโด "
                "จังหวัดช็อลลาใต้ ฉลาด กล้าหาญ และที่สำคัญที่สุดคือมีชื่อเสียงเรื่องความ"
                "ซื่อสัตย์ต่อเจ้าของเพียงคนเดียวไปจนตาย จนได้รับการขึ้นทะเบียนเป็น"
                "สมบัติทางธรรมชาติแห่งชาติหมายเลข 53 ในปี ค.ศ. 1962\n\n"
                "เรื่องราวที่สะท้อนความซื่อสัตย์นี้ได้ดีที่สุดคือเรื่องจริงของ \"แบกกู "
                "สุนัขที่กลับบ้าน\" จากปี ค.ศ. 1993 แบกกูถูกขายจากเกาะจินโดไปอยู่กับ"
                "เจ้าของใหม่ที่แทจอนซึ่งอยู่ห่างไปเกือบ 300 กิโลเมตร เจ็ดเดือนต่อมามัน"
                "หนีออกมาและเดินเท้ากลับไปหาเจ้าของเดิมที่เกาะจินโดจนสำเร็จ ว่ากันว่า"
                "ระหว่างทางมันยังให้กำเนิดลูกสุนัขอีกด้วย เรื่องนี้กลายเป็นข่าวโด่งดัง"
                "ทั่วประเทศ และทุกวันนี้ยังมีรูปปั้นเพื่อเป็นเกียรติแก่แบกกูตั้งอยู่บนเกาะ"
                "จินโด\n\n"
                "ด้วยความภักดีที่มีต่อเจ้าของเพียงคนเดียวเช่นนี้ สุนัขจินโดจึงมีชื่อเสียง"
                "ในเรื่องไม่ค่อยเปิดใจให้ใครง่ายๆ นอกจากเจ้าของของมัน เพราะเรื่องราว"
                "อย่างแบกกูนี่เอง ทุกวันนี้ในเกาหลี สุนัขจินโดจึงมีความหมายมากกว่าแค่"
                "สัตว์เลี้ยงที่น่ารัก แต่กลายเป็นสัญลักษณ์ของความภักดีที่ไม่มีวันเปลี่ยนแปลง"
            ),
            "vi": (
                "Chó Jindo là giống chó bản địa của Hàn Quốc, có nguồn gốc từ đảo "
                "Jindo, tỉnh Nam Jeolla. Thông minh và dũng cảm, giống chó này nổi "
                "tiếng nhất vì lòng trung thành mãnh liệt với một chủ nhân duy nhất "
                "— sự tận tụy mạnh mẽ đến mức giống chó này được công nhận là Bảo "
                "vật Thiên nhiên Quốc gia số 53 của Hàn Quốc vào năm 1962.\n\n"
                "Câu chuyện thể hiện rõ nhất lòng trung thành này là câu chuyện có "
                "thật về Baekgu, \"chú chó tìm đường về nhà,\" năm 1993. Bị bán từ "
                "đảo Jindo đến một chủ mới cách gần 300km ở Daejeon, Baekgu đã trốn "
                "thoát bảy tháng sau đó và đi bộ suốt quãng đường để trở về với chủ "
                "cũ ở Jindo — nghe nói còn sinh một lứa chó con dọc đường. Câu "
                "chuyện trở thành tin tức cả nước, và một bức tượng vinh danh Baekgu "
                "vẫn còn đứng trên đảo Jindo cho đến ngày nay.\n\n"
                "Sự tận tụy chỉ dành cho một người này cũng khiến chó Jindo nổi "
                "tiếng là không dễ dàng thân thiết với ai ngoài chủ của mình. Chính "
                "nhờ những câu chuyện như của Baekgu, ngày nay ở Hàn Quốc, chó Jindo "
                "mang một ý nghĩa vượt xa một thú cưng đáng yêu — nó trở thành biểu "
                "tượng cho lòng trung thành không bao giờ lay chuyển."
            ),
        },
    },
    "gumiho": {
        "order": 10,
        "free": False,
        "category": "folktale",
        "title": {
            "ko": "구미호",
            "en": "Gumiho, the Nine-Tailed Fox",
            "ja": "九尾狐(クミホ)",
            "zh": "九尾狐",
            "th": "กูมิโฮ จิ้งจอกเก้าหาง",
            "vi": "Gumiho, Cáo chín đuôi",
        },
        "summary": {
            "ko": "간을 빼먹는 무서운 요괴에서 사랑스러운 주인공까지 — 아홉 꼬리 여우 이야기",
            "en": "From liver-eating menace to beloved lead — Korea's nine-tailed fox spirit",
            "ja": "肝を狙う恐ろしい妖怪から愛される主人公へ — 九尾狐の物語",
            "zh": "从吃肝的恐怖妖怪到受人喜爱的主角——韩国九尾狐的故事",
            "th": "จากปีศาจกินตับสุดน่ากลัวสู่พระเอกนางเอกสุดเป็นที่รัก — เรื่องราว"
            "จิ้งจอกเก้าหางของเกาหลี",
            "vi": "Từ yêu quái ăn gan đáng sợ đến nhân vật chính được yêu mến — "
            "hồn ma cáo chín đuôi của Hàn Quốc",
        },
        "text": {
            "ko": (
                "구미호는 꼬리가 아홉 개 달린 여우 요괴로, 아주 오래전부터 한국 "
                "설화에 전해 내려와요. 대개 아름다운 여인으로 둔갑해 남자를 유혹한 "
                "뒤 사람이 되기 위해 간을 빼먹는다는 이야기로 잘 알려져 있어요. "
                "정체를 들키지 않고 정해진 기간 동안 사람 간을 일정 개수 이상 "
                "먹어야 완전한 인간이 될 수 있다는 조건이 붙는 경우가 많아서, "
                "무섭기만 한 게 아니라 '인간이 되고 싶었던 존재의 슬픔'도 함께 "
                "담겨 있어요.\n\n"
                "이 이야기를 한국인 전체에게 각인시킨 건 1977년부터 방영된 TV "
                "드라마 〈전설의 고향〉이에요. 여름밤마다 방영되며 몇 세대에 걸쳐 "
                "\"여름=구미호 무서운 이야기\"라는 공식을 만들었어요. 이후 구미호는 "
                "공포의 대상에서 점점 사랑스럽고 안타까운 캐릭터로 재해석되기 "
                "시작해서, 〈내 여자친구는 구미호〉(2010)나 〈구미호뎐〉(2020) 같은 "
                "드라마에서는 인간을 사랑하게 된 구미호가 주인공으로 등장해요.\n\n"
                "사실 아홉 꼬리 여우 이야기는 한국만의 것은 아니고, 동아시아 여러 "
                "나라에 비슷한 형태로 전해져요. 중국 고전 《산해경》에는 원래 "
                "태평성대를 상징하는 상서로운 짐승으로 등장하고, 일본에는 "
                "다마모노마에(玉藻前)라는 이름난 여우 요괴 이야기가 따로 전해 "
                "내려와요. 같은 뿌리에서 출발한 이야기가 나라마다 전혀 다른 "
                "색깔로 자라난 셈이에요.\n\n"
                "그래서 구미호는 오늘날에도 한국 드라마와 영화에서 계속 새롭게 "
                "태어나는 캐릭터예요. 무서운 요괴이면서 동시에 사랑받고 싶어 "
                "하는 존재라는 이 모순적인 매력이, 세대가 바뀌어도 구미호 "
                "이야기가 꾸준히 사랑받는 이유예요."
            ),
            "en": (
                "Gumiho is a fox spirit with nine tails that has appeared in Korean "
                "folklore for centuries. It's best known for shape-shifting into a "
                "beautiful woman who seduces men and eats their livers in order to "
                "become fully human. In many versions, she must do this a set number "
                "of times over a set period without being discovered — a condition "
                "that makes the story more than just scary; it's also the story of a "
                "creature desperately wanting to become human.\n\n"
                "What burned this story into the national memory was the TV series "
                "Jeonseol-ui Gohyang (\"Hometown of Legends\"), which aired starting in "
                "1977. Broadcast every summer night, it became a generational ritual — "
                "summer meant gumiho scare stories. Over time, gumiho shifted from pure "
                "horror into a more sympathetic, even lovable figure: in shows like My "
                "Girlfriend Is a Gumiho (2010) and Tale of the Nine-Tailed (2020), a "
                "gumiho who has fallen in love with a human becomes the lead "
                "character.\n\n"
                "The nine-tailed fox isn't unique to Korea — similar figures appear "
                "across East Asia. In the Chinese classic Shan Hai Jing, it originally "
                "appears as an auspicious creature, a sign of a peaceful and prosperous "
                "reign. Japan has its own well-known fox spirit legend, Tamamo-no-Mae. "
                "The same root story simply grew into very different shapes in each "
                "place.\n\n"
                "That's why gumiho keeps being reborn in Korean dramas and films today. "
                "A fearsome spirit that also just wants to be loved — that contradiction "
                "is exactly why the story keeps resonating, generation after "
                "generation."
            ),
            "ja": (
                "九尾狐(クミホ)は尾が九本ある狐の妖怪で、大昔から韓国の説話に伝わ"
                "ってきました。美しい女性に化けて男性を誘惑した後、人間になるために"
                "肝を食べるという話でよく知られています。正体を見破られずに決められ"
                "た期間内に一定数以上の人間の肝を食べなければ完全な人間になれない、"
                "という条件がつくことが多く、単に怖いだけでなく「人間になりたかった"
                "存在の悲しみ」も同時に描かれています。\n\n"
                "この話を韓国人全体の記憶に刻んだのは、1977年から放送されたTVドラ"
                "マ〈伝説の故郷〉です。夏の夜ごとに放送され、何世代にもわたって「夏"
                "といえば九尾狐の怖い話」という定番を作りました。その後、九尾狐は恐"
                "怖の対象から次第に愛らしく切ない存在へと再解釈されるようになり、"
                "〈私の彼女は九尾狐〉(2010)や〈九尾狐伝〉(2020)のようなドラマで"
                "は、人間を愛してしまった九尾狐が主人公として登場します。\n\n"
                "実は九尾狐の話は韓国だけのものではなく、東アジアの複数の国に似た"
                "形で伝わっています。中国の古典『山海経』では本来、太平の世を象徴す"
                "るめでたい獣として登場し、日本には玉藻前(たまものまえ)という名高"
                "い狐の妖怪の話が別に伝わっています。同じ根から始まった話が、それぞ"
                "れの国でまったく異なる色に育っていったというわけです。\n\n"
                "だからこそ、九尾狐は今日でも韓国のドラマや映画の中で新しく生まれ変"
                "わり続けているキャラクターです。恐ろしい妖怪でありながら同時に愛さ"
                "れたいと願う存在——この矛盾した魅力こそが、世代が変わっても九尾狐"
                "の物語が愛され続ける理由です。"
            ),
            "zh": (
                "九尾狐是一种拥有九条尾巴的狐狸精怪,自古以来便流传于韩国民间传说"
                "中。它最广为人知的形象是化身美丽女子引诱男子,再吃掉对方的肝以求"
                "变成完整的人类。许多版本还附带条件:必须在不被识破真身的情况下,"
                "于限定时间内吃下一定数量的人肝,才能彻底成人——这让故事不只是恐"
                "怖,也同时讲述了一个渴望成为人类的存在的悲哀。\n\n"
                "真正把这个故事烙进全体韩国人记忆的,是1977年开始播出的电视剧《传"
                "说的故乡》。这部剧每年夏夜播出,几代人由此形成了\"夏天=九尾狐恐怖"
                "故事\"的固定印象。此后,九尾狐逐渐从恐怖对象被重新诠释为惹人怜爱、"
                "令人心疼的角色,在《我的女友是九尾狐》(2010)或《九尾狐传》"
                "(2020)等剧中,爱上人类的九尾狐甚至成为主角。\n\n"
                "其实九尾狐的故事并非韩国独有,在东亚多个国家都流传着类似的形象。"
                "中国古籍《山海经》中,它原本是象征太平盛世的祥瑞之兽;日本也有自己"
                "广为人知的狐妖传说——玉藻前。同一个根源的故事,在不同的地方长成了"
                "截然不同的样貌。\n\n"
                "正因如此,九尾狐至今仍在韩国的电视剧和电影中不断被重新演绎、焕发"
                "新生。既是令人生畏的妖怪,又渴望被爱——这种矛盾的魅力,正是九尾狐"
                "的故事历经世代仍然备受喜爱的原因。"
            ),
            "th": (
                "กูมิโฮเป็นปีศาจจิ้งจอกที่มีหางเก้าหาง สืบทอดมาในนิทานพื้นบ้านเกาหลี"
                "ตั้งแต่โบราณกาล เป็นที่รู้จักดีที่สุดจากเรื่องราวที่มันแปลงร่างเป็นหญิงสาว"
                "สวยเพื่อล่อลวงผู้ชาย แล้วกินตับของพวกเขาเพื่อกลายเป็นมนุษย์อย่าง"
                "สมบูรณ์ หลายเวอร์ชันมีเงื่อนไขว่าต้องกินตับมนุษย์ให้ครบจำนวนที่กำหนด"
                "ภายในระยะเวลาหนึ่งโดยไม่ถูกจับได้ว่าเป็นปีศาจ เงื่อนไขนี้ทำให้เรื่องราว"
                "ไม่ได้น่ากลัวเพียงอย่างเดียว แต่ยังแฝงความเศร้าของสิ่งมีชีวิตที่เพียงอยาก"
                "เป็นมนุษย์ไว้ด้วย\n\n"
                "สิ่งที่ทำให้เรื่องนี้ฝังลึกอยู่ในความทรงจำของคนเกาหลีทั้งประเทศคือละคร"
                "โทรทัศน์เรื่อง 〈บ้านเกิดแห่งตำนาน〉 ที่ออกอากาศตั้งแต่ปี ค.ศ. 1977 "
                "ออกอากาศทุกคืนฤดูร้อนจนกลายเป็นธรรมเนียมข้ามรุ่นที่ว่า \"หน้าร้อน = "
                "เรื่องผีกูมิโฮสยองขวัญ\" หลังจากนั้น กูมิโฮก็ค่อยๆ ถูกตีความใหม่จากสิ่งที่"
                "น่ากลัวกลายเป็นตัวละครที่น่ารักและน่าเห็นใจมากขึ้น ในละครอย่าง 〈แฟนฉัน"
                "คือกูมิโฮ〉 (2010) หรือ 〈ตำนานกูมิโฮเก้าหาง〉 (2020) กูมิโฮที่ตกหลุมรัก"
                "มนุษย์กลายมาเป็นตัวเอกของเรื่อง\n\n"
                "แท้จริงแล้วเรื่องราวจิ้งจอกเก้าหางไม่ได้มีเฉพาะในเกาหลีเท่านั้น แต่ยัง"
                "ปรากฏในรูปแบบคล้ายกันในหลายประเทศทั่วเอเชียตะวันออก ในคัมภีร์จีน"
                "โบราณ 《ซานไห่จิง》 มันปรากฏตัวในฐานะสัตว์มงคลที่เป็นสัญลักษณ์ของยุค"
                "สมัยแห่งสันติสุข ส่วนญี่ปุ่นก็มีตำนานปีศาจจิ้งจอกที่มีชื่อเสียงของตนเองคือ "
                "ทามาโมะโนะมาเอะ เรื่องราวที่มีรากเดียวกันได้เติบโตออกมาเป็นรูปลักษณ์"
                "ที่แตกต่างกันไปในแต่ละแห่ง\n\n"
                "นี่เองคือเหตุผลที่กูมิโฮยังคงถือกำเนิดใหม่อยู่เสมอในละครและภาพยนตร์"
                "เกาหลีจนถึงทุกวันนี้ การเป็นทั้งปีศาจที่น่าสะพรึงกลัวและในขณะเดียวกันก็"
                "เป็นสิ่งมีชีวิตที่เพียงอยากได้รับความรัก ความขัดแย้งในตัวเองนี้เองที่ทำให้"
                "เรื่องราวของกูมิโฮยังคงเป็นที่รักข้ามรุ่นสู่รุ่นเรื่อยมา"
            ),
            "vi": (
                "Gumiho là một hồn ma cáo có chín cái đuôi, xuất hiện trong văn hóa "
                "dân gian Hàn Quốc từ rất lâu đời. Nó được biết đến nhiều nhất qua "
                "hình ảnh biến thành một người phụ nữ xinh đẹp để quyến rũ đàn ông, "
                "rồi ăn gan của họ để trở thành người hoàn toàn. Trong nhiều phiên "
                "bản, nó phải làm điều này đủ số lần quy định trong một khoảng thời "
                "gian nhất định mà không bị phát hiện — điều kiện khiến câu chuyện "
                "không chỉ đáng sợ, mà còn là câu chuyện về một sinh vật khao khát "
                "được trở thành con người.\n\n"
                "Điều đã khắc sâu câu chuyện này vào ký ức của toàn thể người Hàn "
                "Quốc là bộ phim truyền hình Jeonseol-ui Gohyang (\"Quê hương của "
                "truyền thuyết\"), phát sóng từ năm 1977. Được chiếu vào mỗi đêm hè, "
                "nó trở thành một nghi thức xuyên thế hệ — mùa hè đồng nghĩa với "
                "những câu chuyện rùng rợn về gumiho. Theo thời gian, gumiho dần "
                "chuyển từ hình tượng thuần kinh dị sang một nhân vật đáng thương, "
                "thậm chí đáng yêu hơn: trong những bộ phim như My Girlfriend Is a "
                "Gumiho (2010) và Tale of the Nine-Tailed (2020), một gumiho đem "
                "lòng yêu con người trở thành nhân vật chính.\n\n"
                "Thực ra, cáo chín đuôi không phải là hình tượng riêng có của Hàn "
                "Quốc — những hình tượng tương tự xuất hiện khắp Đông Á. Trong cổ "
                "thư Trung Hoa Sơn Hải Kinh, nó vốn xuất hiện như một linh vật cát "
                "tường, báo hiệu một thời đại thái bình thịnh trị. Nhật Bản cũng có "
                "huyền thoại hồ ly tinh nổi tiếng của riêng mình, Tamamo-no-Mae. "
                "Cùng một câu chuyện gốc đơn giản là đã lớn lên thành những hình "
                "hài rất khác nhau ở mỗi nơi.\n\n"
                "Đó là lý do gumiho vẫn không ngừng được tái sinh trong phim truyền "
                "hình và điện ảnh Hàn Quốc ngày nay. Một hồn ma đáng sợ nhưng đồng "
                "thời cũng chỉ muốn được yêu thương — chính sự mâu thuẫn đó là lý do "
                "câu chuyện này vẫn tiếp tục gây tiếng vang qua từng thế hệ."
            ),
        },
    },
    "hahoe_talchum": {
        "order": 11,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "하회탈춤",
            "en": "Hahoe Mask Dance",
            "ja": "河回タルチュム(仮面劇)",
            "zh": "河回假面舞",
            "th": "ระบำหน้ากากฮเวโฮ (Hahoe Talchum)",
            "vi": "Múa mặt nạ Hahoe (Hahoe Talchum)",
        },
        "summary": {
            "ko": "웃는 탈 뒤에 담긴 풍자와 기원 — 유네스코가 인정한 한국 탈춤의 대표작",
            "en": "Behind every laughing mask: centuries of village ritual and sharp-edged satire — a UNESCO-listed Korean tradition",
            "ja": "笑う仮面の裏に込められた風刺と祈り — ユネスコが認めた韓国の仮面劇",
            "zh": "笑脸面具背后的讽刺与祈愿——被联合国教科文组织认定的韩国假面舞",
            "th": "เบื้องหลังหน้ากากที่ยิ้มแย้มคือการเสียดสีและคำอธิษฐานที่สืบทอดมาหลายร้อยปี — มรดกทางวัฒนธรรมของเกาหลีที่ยูเนสโกรับรอง",
            "vi": "Đằng sau chiếc mặt nạ đang cười là sự châm biếm và lời cầu nguyện lưu truyền hàng trăm năm — di sản Hàn Quốc được UNESCO công nhận",
        },
        "text": {
            "ko": (
                "경북 안동의 하회마을에서는 수백 년째 '하회탈춤'이라는 이름의 탈춤이 "
                "이어져 내려오고 있습니다. 원래는 마을 수호신에게 풍년과 안녕을 비는 "
                "마을굿 '별신굿'의 한 부분으로, 오리나무를 직접 깎아 만든 탈을 쓰고 "
                "공연했습니다.\n\n"
                "이 탈춤에는 거만한 양반, 파계승, 어수룩한 하인처럼 저마다 다른 탈을 "
                "쓴 등장인물들이 나와 위선적인 지배층과 계율을 어긴 승려를 거침없이 "
                "풍자합니다. 탈을 쓰면 연기자의 정체가 가려지기 때문에, 평소라면 감히 "
                "입 밖에 내지 못할 이야기도 웃음 속에 담아낼 수 있었습니다. 하회탈춤은 "
                "단순한 놀이가 아니라, 마을 사람들의 답답한 마음을 씻어내는 자리이기도 "
                "했습니다.\n\n"
                "지금은 하회탈 일부가 국보로 지정되어 있고, 2022년에는 하회별신굿탈놀이를 "
                "포함한 한국의 탈춤 전체가 유네스코 인류무형문화유산으로 등재되었습니다. "
                "오늘날에도 하회마을에서는 정기적으로 공연이 열려, 방문객들이 실제 탈춤을 "
                "직접 볼 수 있습니다."
            ),
            "en": (
                "For centuries, the village of Hahoe near Andong has kept alive a mask "
                "dance called Hahoe Talchum. It began as part of \"byeolsin-gut,\" a "
                "village ritual asking the local guardian spirit for a good harvest and "
                "peace, performed by dancers wearing wooden masks hand-carved from "
                "alder wood.\n\n"
                "The performance features stock characters — a pompous nobleman, a "
                "corrupt monk, a foolish servant — each with their own mask, and it "
                "doesn't hold back: it openly mocks hypocritical elites and morally "
                "bankrupt clergy. Because a mask hid the performer's identity, ordinary "
                "villagers could say things through comedy that they'd never dare say "
                "to a noble's face. Hahoe Talchum wasn't just entertainment — it was a "
                "pressure valve for a whole village's frustrations.\n\n"
                "Some of the original Hahoe masks are now designated National "
                "Treasures, and in 2022, Korean mask dance drama as a whole (including "
                "Hahoe Byeolsingut Talnori) was added to UNESCO's Representative List "
                "of the Intangible Cultural Heritage of Humanity. The dance is still "
                "performed regularly in Hahoe Village today, where visitors can watch "
                "it live."
            ),
            "ja": (
                "韓国・安東(アンドン)の河回(ハフェ)村では、何百年も前から「河回タル"
                "チュム」と呼ばれる仮面劇が受け継がれてきました。もともとは村の守護神に"
                "豊作と安寧を祈る村の祭り「別神グッ(ピョルシングッ)」の一部で、オリノキ"
                "(ハンノキ)を彫って作った仮面をかぶって演じられます。\n\n"
                "この劇には、傲慢な両班(ヤンバン、貴族)、堕落した僧侶、間の抜けた下男"
                "など、それぞれ違う仮面をかぶった定番の登場人物が現れ、偽善的な支配層や"
                "戒律を破った僧侶を遠慮なく風刺します。仮面をかぶれば正体を隠せるため、"
                "普段なら決して口にできないことも、笑いの中で語ることができました。河回"
                "タルチュムは単なる娯楽ではなく、村人たちの鬱憤を晴らす場でもあったの"
                "です。\n\n"
                "河回の仮面の一部は現在、韓国の国宝に指定されており、2022年には河回別神"
                "グッタルノリを含む韓国の仮面劇全体がユネスコ人類無形文化遺産に登録され"
                "ました。今日でも河回村では定期的に公演が行われ、訪れる人々は実際にこの"
                "仮面劇を見ることができます。"
            ),
            "zh": (
                "数百年来,位于安东的河回村一直传承着一种名为\"河回假面舞\"的传统表演。"
                "它最初是村落祭祀\"别神祭\"的一部分,村民借此向守护神祈求丰收与平安,"
                "表演者佩戴的正是用桤木手工雕刻而成的面具。\n\n"
                "剧中登场的都是固定角色——傲慢的两班贵族、堕落的僧侣、憨傻的仆人,各自"
                "戴着专属的面具,毫不留情地讽刺虚伪的权贵和败坏戒律的僧人。因为面具能够"
                "隐藏表演者的真实身份,普通百姓才得以借着笑声说出平日绝不敢当面说出的"
                "话。河回假面舞不仅仅是娱乐,更是让全村人释放郁闷情绪的一个出口。\n\n"
                "如今,部分河回面具已被指定为韩国国宝,2022年,包括河回别神祭假面舞在内"
                "的韩国假面舞整体被列入联合国教科文组织人类非物质文化遗产代表作名录。"
                "时至今日,河回村仍会定期举行假面舞演出,游客可以亲眼观看这一传统表演。"
            ),
            "th": (
                "หมู่บ้านฮเวโฮ (Hahoe) ใกล้เมืองอันดงได้สืบทอดการแสดงระบำสวมหน้ากากที่"
                "เรียกว่า \"ฮเวโฮทัลชุม\" มาหลายร้อยปี เดิมทีเป็นส่วนหนึ่งของพิธีกรรม"
                "ประจำหมู่บ้านที่เรียกว่า \"พยอลชินกุต\" เพื่อขอพรจากเทพผู้พิทักษ์"
                "หมู่บ้านให้พืชผลอุดมสมบูรณ์และความสงบสุข โดยผู้แสดงจะสวมหน้ากากที่"
                "แกะสลักด้วยมือจากไม้ออลเดอร์\n\n"
                "การแสดงนี้มีตัวละครประจำที่ชัดเจน — ขุนนางผู้หยิ่งยโส พระที่เสื่อมศีล "
                "คนรับใช้ที่ดูโง่เขลา แต่ละตัวสวมหน้ากากของตัวเอง และไม่ลังเลที่จะเสียดสี"
                "ชนชั้นสูงจอมปลอมและพระที่ประพฤติผิดศีลอย่างตรงไปตรงมา เพราะหน้ากากช่วย"
                "ปิดบังตัวตนของผู้แสดง ชาวบ้านธรรมดาจึงสามารถพูดสิ่งที่ปกติไม่กล้าพูด"
                "ต่อหน้าขุนนางผ่านเสียงหัวเราะได้ ฮเวโฮทัลชุมจึงไม่ใช่แค่ความบันเทิง "
                "แต่ยังเป็นทางระบายความอึดอัดของทั้งหมู่บ้านอีกด้วย\n\n"
                "ปัจจุบันหน้ากากฮเวโฮบางชิ้นได้รับการขึ้นทะเบียนเป็นสมบัติของชาติเกาหลี "
                "และในปี ค.ศ. 2022 ระบำหน้ากากเกาหลีโดยรวม (รวมถึงฮเวโฮพยอลชินกุตทัลโนรี) "
                "ได้รับการขึ้นทะเบียนเป็นมรดกทางวัฒนธรรมที่จับต้องไม่ได้ของมนุษยชาติโดย"
                "ยูเนสโก ทุกวันนี้หมู่บ้านฮเวโฮยังคงจัดการแสดงอย่างสม่ำเสมอ นักท่องเที่ยว"
                "สามารถชมการแสดงสดได้จริง"
            ),
            "vi": (
                "Suốt hàng trăm năm, ngôi làng Hahoe gần Andong đã gìn giữ một điệu múa "
                "mặt nạ có tên Hahoe Talchum. Ban đầu nó là một phần của nghi lễ làng "
                "\"byeolsin-gut\", cầu xin vị thần bảo hộ ban cho mùa màng bội thu và "
                "bình an, với những người biểu diễn đeo mặt nạ được chạm khắc thủ công "
                "từ gỗ cây tống quán sủi (alder).\n\n"
                "Vở diễn có những nhân vật cố định — một quý tộc (yangban) kiêu ngạo, "
                "một nhà sư sa đọa, một người hầu ngờ nghệch — mỗi người đeo một chiếc "
                "mặt nạ riêng, và không ngần ngại châm biếm thẳng thừng giới quý tộc "
                "giả tạo cùng các nhà sư phá giới. Vì mặt nạ che giấu danh tính người "
                "biểu diễn, dân làng bình thường mới có thể nói ra, thông qua tiếng "
                "cười, những điều mà bình thường họ không bao giờ dám nói thẳng trước "
                "mặt quý tộc. Hahoe Talchum không chỉ là giải trí — đó còn là một van "
                "xả cho những bức xúc dồn nén của cả ngôi làng.\n\n"
                "Ngày nay, một số mặt nạ Hahoe nguyên bản đã được công nhận là Bảo vật "
                "Quốc gia, và vào năm 2022, múa mặt nạ Hàn Quốc nói chung (bao gồm cả "
                "Hahoe Byeolsingut Talnori) đã được UNESCO đưa vào Danh sách Di sản "
                "Văn hóa Phi vật thể Đại diện của Nhân loại. Cho đến hôm nay, làng "
                "Hahoe vẫn thường xuyên tổ chức biểu diễn, và du khách có thể xem trực "
                "tiếp điệu múa này."
            ),
        },
    },
    "jumong": {
        "order": 12,
        "free": False,
        "category": "figure",
        "title": {
            "ko": "주몽(동명성왕)",
            "en": "Jumong (King Dongmyeong)",
            "ja": "朱蒙(チュモン、東明聖王)",
            "zh": "朱蒙(东明圣王)",
            "th": "จูมง (พระเจ้าทงเมียงซอง)",
            "vi": "Jumong (Vua Dongmyeong)",
        },
        "summary": {
            "ko": "알에서 태어나 활 솜씨로 이름을 얻은 소년, 고구려를 세우다",
            "en": "Born from an egg, famed for his archery — the boy who founded the kingdom of Goguryeo",
            "ja": "卵から生まれ、弓の腕前で名を得た少年 — 高句麗を建てた王",
            "zh": "从卵中诞生、以箭术闻名的少年——建立高句丽的国王",
            "th": "เกิดจากไข่ มีชื่อเสียงด้านการยิงธนู — เด็กหนุ่มผู้ก่อตั้งอาณาจักรโคกูรยอ",
            "vi": "Sinh ra từ một quả trứng, nổi tiếng với tài bắn cung — chàng trai lập nên vương quốc Goguryeo",
        },
        "text": {
            "ko": (
                "부여의 궁궐에서, 강의 신 하백의 딸 유화는 햇빛을 받은 뒤 알을 하나 "
                "낳았습니다. 그 알에서 태어난 아이가 바로 주몽입니다. 어릴 때부터 활을 "
                "쏘면 백발백중이었기에, 부여 말로 \"활을 잘 쏘는 사람\"이라는 뜻의 "
                "'주몽'이라는 이름을 얻었습니다.\n\n"
                "주몽의 재능을 시기한 부여의 왕자들은 그를 죽이려 했고, 결국 주몽은 "
                "몇몇 동료들과 함께 남쪽으로 도망쳤습니다. 뒤쫓는 군사에 강물이 가로막혀 "
                "오도 가도 못하게 되었을 때, 물고기와 자라들이 몰려와 몸으로 다리를 놓아 "
                "주몽 일행을 건너게 해주었다고 전해집니다.\n\n"
                "강을 건넌 주몽은 졸본 땅에 자리를 잡고 기원전 37년, 고구려를 "
                "세웠습니다. 활 잘 쏘는 소년이 나라를 세운 왕이 되기까지의 이야기는 "
                "오늘날까지 한국인들에게 가장 잘 알려진 건국 신화 중 하나로 전해지고 "
                "있습니다."
            ),
            "en": (
                "In the palace of Buyeo, Yuhwa — daughter of the river god Habaek — was "
                "touched by sunlight and laid an egg. From that egg came a boy named "
                "Jumong. From childhood his archery was so precise that he was given "
                "the name \"Jumong,\" meaning \"skilled archer\" in the language of "
                "Buyeo.\n\n"
                "Jealous of his talent, Buyeo's princes plotted to kill him, so Jumong "
                "fled south with a handful of companions. When a river blocked their "
                "escape from the pursuing soldiers, fish and turtles are said to have "
                "gathered and formed a living bridge, carrying them safely across.\n\n"
                "Once across the river, Jumong settled in the land of Jolbon and "
                "founded the kingdom of Goguryeo in 37 BCE. The story of the "
                "archer-boy who became a founding king remains one of Korea's "
                "best-known origin myths today."
            ),
            "ja": (
                "扶余の宮殿で、川の神ハベクの娘ユファは日の光を浴びた後、一つの卵を"
                "産みました。その卵から生まれた子どもが朱蒙です。幼い頃から弓を射れば"
                "百発百中だったため、扶余の言葉で「弓の名手」を意味する「朱蒙」という"
                "名がつけられました。\n\n"
                "朱蒙の才能を妬んだ扶余の王子たちは彼を殺そうとし、朱蒙は仲間数人と"
                "ともに南へ逃げました。追っ手の軍勢に川で行く手を阻まれたとき、魚と"
                "亀の群れが集まって橋のように体を並べ、一行を無事に渡らせてくれたと"
                "伝えられています。\n\n"
                "川を渡った朱蒙は卒本の地に腰を落ち着け、紀元前37年、高句麗を建国し"
                "ました。弓の名手だった少年が建国の王になるまでのこの物語は、今日でも"
                "韓国で最もよく知られた建国神話の一つとして語り継がれています。"
            ),
            "zh": (
                "在扶余王宫中,河神河伯之女柳花被阳光照射后产下一枚卵,从这枚卵中"
                "诞生的男孩便是朱蒙。他自幼射箭百发百中,因此获得了在扶余语中意为"
                "\"神射手\"的名字——朱蒙。\n\n"
                "扶余的王子们嫉妒朱蒙的才能,图谋加害于他,朱蒙于是带着几名同伴逃往"
                "南方。追兵将他们逼到河边、走投无路之际,据说成群的鱼和乌龟聚拢过来,"
                "用身体搭成一座桥,让他们平安渡过了河流。\n\n"
                "渡河之后,朱蒙在卒本安顿下来,于公元前37年建立了高句丽。这个从神射手"
                "少年成长为开国之王的故事,至今仍是韩国最广为人知的建国神话之一。"
            ),
            "th": (
                "ในวังของอาณาจักรบูยอ ยูฮวา ธิดาของเทพแห่งแม่น้ำฮาแบ็ก ได้รับแสงอาทิตย์"
                "ส่องต้องตัวแล้วให้กำเนิดไข่ฟองหนึ่ง เด็กที่เกิดจากไข่ฟองนั้นคือจูมง "
                "เขายิงธนูแม่นยำมาตั้งแต่เด็ก จึงได้ชื่อว่า \"จูมง\" ซึ่งแปลว่า \"นักยิงธนู"
                "ฝีมือเยี่ยม\" ในภาษาบูยอ\n\n"
                "บรรดาเจ้าชายแห่งบูยอที่อิจฉาความสามารถของจูมงพยายามจะฆ่าเขา จูมงจึงหนี"
                "ลงใต้พร้อมสหายไม่กี่คน เมื่อกองทัพที่ไล่ตามมาบีบให้พวกเขาจนมุมที่ริม"
                "แม่น้ำ มีเรื่องเล่าว่าฝูงปลาและเต่าพากันมารวมตัวต่อกันเป็นสะพาน "
                "ช่วยให้พวกเขาข้ามแม่น้ำไปได้อย่างปลอดภัย\n\n"
                "หลังข้ามแม่น้ำแล้ว จูมงได้ตั้งถิ่นฐานที่ดินแดนโจลบน และก่อตั้งอาณาจักร"
                "โคกูรยอขึ้นในปี 37 ก่อนคริสตกาล เรื่องราวของเด็กหนุ่มนักยิงธนูที่กลาย"
                "มาเป็นกษัตริย์ผู้ก่อตั้งอาณาจักรยังคงเป็นหนึ่งในตำนานการก่อตั้งชาติที่"
                "คนเกาหลีรู้จักดีที่สุดจนถึงทุกวันนี้"
            ),
            "vi": (
                "Tại cung điện Buyeo, Yuhwa — con gái của thần sông Habaek — được ánh "
                "mặt trời chiếu vào rồi sinh ra một quả trứng. Từ quả trứng đó, một cậu "
                "bé tên Jumong ra đời. Từ nhỏ, cậu bắn cung trăm phát trăm trúng, nên "
                "được đặt tên là \"Jumong\", nghĩa là \"người bắn cung tài giỏi\" trong "
                "tiếng Buyeo.\n\n"
                "Ghen tị với tài năng của Jumong, các hoàng tử Buyeo âm mưu giết hại "
                "cậu, khiến Jumong phải chạy trốn về phương nam cùng vài người bạn đồng "
                "hành. Khi bị quân truy đuổi dồn đến bờ sông không lối thoát, tương "
                "truyền đàn cá và rùa đã tụ lại, xếp thân mình thành một cây cầu, giúp "
                "họ vượt sông an toàn.\n\n"
                "Sau khi vượt sông, Jumong định cư tại vùng đất Jolbon và lập nên vương "
                "quốc Goguryeo vào năm 37 trước Công nguyên. Câu chuyện về chàng trai "
                "bắn cung tài giỏi trở thành vị vua lập quốc vẫn còn là một trong những "
                "huyền thoại lập quốc nổi tiếng nhất của Hàn Quốc cho đến ngày nay."
            ),
        },
    },
    "iljimae": {
        "order": 13,
        "free": False,
        "category": "folktale",
        "title": {
            "ko": "일지매",
            "en": "Iljimae",
            "ja": "一枝梅(イルジメ)",
            "zh": "一枝梅",
            "th": "อิลจีเม",
            "vi": "Iljimae",
        },
        "summary": {
            "ko": "탐관오리를 벌하고 매화 가지를 남긴 의적 — 시대를 넘어 사랑받은 정의의 도둑",
            "en": "The outlaw who punished corrupt officials and left a plum branch behind — a beloved Robin Hood figure across generations",
            "ja": "腐敗した役人を懲らしめ、梅の枝を残した義賊 — 時代を超えて愛された正義の盗賊",
            "zh": "惩治贪官、留下一枝梅花的义贼——跨越时代备受喜爱的正义之盗",
            "th": "โจรผู้ลงโทษขุนนางฉ้อฉลและทิ้งกิ่งดอกบ๊วยไว้ — วีรบุรุษโจรแห่งความยุติธรรมที่คนรักข้ามยุคสมัย",
            "vi": "Kẻ trộm trừng phạt quan tham và để lại một cành hoa mai — người hùng nghĩa hiệp được yêu mến qua nhiều thế hệ",
        },
        "text": {
            "ko": (
                "조선 시대, 밤마다 부패한 관리와 탐욕스러운 부자들의 곳간을 털어 가난한 "
                "이들에게 나누어 준 도둑이 있었습니다. 그는 자신이 다녀간 자리에 매화 "
                "가지 하나를 남겼는데, 그래서 사람들은 그를 '일지매(一枝梅)', 즉 "
                "'매화 한 가지'라고 불렀습니다.\n\n"
                "사실 일지매 이야기의 뿌리는 중국 명나라 시대의 옛이야기에서 "
                "시작되었지만, 1970~80년대 한국의 만화와 드라마를 거치며 완전히 "
                "한국적인 의적 영웅으로 다시 태어났습니다. 얼굴을 가린 채 홀연히 나타나 "
                "억울한 백성의 편에 서는 모습은 여러 세대에 걸쳐 큰 사랑을 받았습니다.\n\n"
                "오늘날에도 일지매는 부패한 권력에 맞서 약자를 지키는 정의의 상징으로 "
                "여러 드라마와 영화 속에서 계속 되살아나고 있습니다. 실존 인물은 "
                "아니지만, 정의를 향한 사람들의 오래된 바람이 만들어낸 영웅이라 할 수 "
                "있습니다."
            ),
            "en": (
                "In the Joseon era, a thief is said to have raided the storehouses of "
                "corrupt officials and greedy nobles by night, giving what he took to "
                "the poor. At every scene, he left behind a single plum branch — which "
                "is why people called him \"Iljimae,\" meaning \"one branch of plum "
                "blossoms.\"\n\n"
                "The story actually traces back to an old tale from Ming-dynasty "
                "China, but through Korean comics and TV dramas of the 1970s and 80s, "
                "it was reborn as a fully Korean outlaw hero. A masked figure who "
                "appeared out of nowhere to stand up for the wronged captivated "
                "generations of audiences.\n\n"
                "Even today, Iljimae keeps returning in dramas and films as a symbol "
                "of justice standing up to corrupt power on behalf of the powerless. "
                "He was never a real person — but he's the hero that people's "
                "long-held wish for justice created."
            ),
            "ja": (
                "朝鮮時代、夜な夜な腐敗した役人や強欲な富豪の蔵から金品を盗み、"
                "貧しい人々に分け与えた盗賊がいたと伝えられています。彼は現場に必ず"
                "梅の枝を一本残していったため、人々は彼を「一枝梅(イルジメ)」、つまり"
                "「梅の一枝」と呼びました。\n\n"
                "実はこの物語の原型は中国・明代の古い説話に遡りますが、1970~80年代の"
                "韓国の漫画やドラマを通して、完全に韓国的な義賊ヒーローとして生まれ"
                "変わりました。覆面姿でふと現れ、理不尽な目に遭った庶民の側に立つその"
                "姿は、何世代にもわたって大きな愛を集めました。\n\n"
                "今日でも一枝梅は、腐敗した権力に立ち向かい弱者を守る正義の象徴として、"
                "数々のドラマや映画の中で繰り返し蘇っています。実在の人物ではありません"
                "が、正義を求める人々の長年の願いが生み出したヒーローだと言えるでしょう。"
            ),
            "zh": (
                "相传在朝鲜王朝时期,有一名盗贼夜夜潜入贪官污吏与贪婪富豪的库房,将"
                "财物分给穷苦百姓。他每次作案现场都会留下一枝梅花,因此人们称他为"
                "\"一枝梅\"。\n\n"
                "其实这个故事的原型可以追溯到中国明代的古老传说,但经过20世纪七八十"
                "年代韩国漫画和电视剧的演绎,它彻底蜕变成了一位地道的韩国义贼英雄。他"
                "蒙面出没、飘然而至,总是站在蒙冤百姓一边,这一形象打动了好几代观众。"
                "\n\n"
                "直至今日,一枝梅仍不断在电视剧和电影中重新登场,作为对抗腐败权力、"
                "守护弱者的正义象征。他并非真实存在的历史人物,却是人们对正义的长久"
                "渴望所塑造出的英雄。"
            ),
            "th": (
                "ในยุคโชซอน มีเรื่องเล่าถึงโจรคนหนึ่งที่แอบเข้าไปในคลังของขุนนางฉ้อฉล"
                "และเศรษฐีโลภมากยามค่ำคืน แล้วนำทรัพย์สินไปแจกจ่ายให้คนยากจน ทุกครั้งที่"
                "ก่อเหตุเขาจะทิ้งกิ่งดอกบ๊วยไว้หนึ่งกิ่ง ผู้คนจึงเรียกเขาว่า \"อิลจีเม\" "
                "ซึ่งแปลว่า \"กิ่งดอกบ๊วยหนึ่งกิ่ง\"\n\n"
                "แท้จริงแล้วต้นกำเนิดของเรื่องนี้ย้อนไปถึงนิทานเก่าแก่จากจีนสมัยราชวงศ์"
                "หมิง แต่ผ่านการ์ตูนและละครโทรทัศน์เกาหลีในยุค 1970-80 เรื่องนี้ได้เกิด"
                "ใหม่เป็นวีรบุรุษโจรแบบเกาหลีอย่างสมบูรณ์ ภาพของชายสวมหน้ากากที่ปรากฏตัว"
                "ขึ้นอย่างฉับพลันเพื่อยืนหยัดเคียงข้างผู้ที่ถูกกระทำอย่างไม่เป็นธรรม "
                "ตรึงใจผู้ชมมาหลายชั่วอายุคน\n\n"
                "แม้ทุกวันนี้ อิลจีเมก็ยังคงถูกนำกลับมาสร้างเป็นละครและภาพยนตร์ครั้งแล้ว"
                "ครั้งเล่า ในฐานะสัญลักษณ์ของความยุติธรรมที่ยืนหยัดต่อต้านอำนาจฉ้อฉลเพื่อ"
                "ปกป้องผู้อ่อนแอ แม้เขาจะไม่ใช่บุคคลที่มีตัวตนจริง แต่ก็เป็นวีรบุรุษที่"
                "เกิดจากความปรารถนาอันยาวนานของผู้คนที่มีต่อความยุติธรรม"
            ),
            "vi": (
                "Vào thời Joseon, tương truyền có một tên trộm đêm đêm đột nhập vào "
                "kho của quan tham và phú hào keo kiệt, lấy của cải chia cho người "
                "nghèo. Mỗi lần gây án, hắn đều để lại một cành hoa mai — vì vậy người "
                "ta gọi hắn là \"Iljimae\", nghĩa là \"một cành mai\".\n\n"
                "Thực ra, câu chuyện này bắt nguồn từ một truyện cổ Trung Hoa thời nhà "
                "Minh, nhưng qua truyện tranh và phim truyền hình Hàn Quốc thập niên "
                "1970-80, nó đã được tái sinh hoàn toàn thành một anh hùng nghĩa hiệp "
                "thuần Hàn Quốc. Hình ảnh một người đàn ông đeo mặt nạ bất ngờ xuất "
                "hiện để bênh vực những kẻ chịu oan ức đã chinh phục nhiều thế hệ khán "
                "giả.\n\n"
                "Cho đến ngày nay, Iljimae vẫn liên tục trở lại trong phim truyền hình "
                "và điện ảnh như một biểu tượng của công lý đứng lên chống lại quyền "
                "lực tham nhũng để bảo vệ kẻ yếu. Dù không phải là nhân vật có thật, "
                "nhưng đó là người hùng được tạo nên từ khát vọng công lý lâu đời của "
                "con người."
            ),
        },
    },
    "yeonorang_seonyeo": {
        "order": 14,
        "free": False,
        "category": "folktale",
        "title": {
            "ko": "연오랑과 세오녀",
            "en": "Yeonorang and Seo-nyeo",
            "ja": "延烏郎(ヨノラン)と細烏女(セオニョ)",
            "zh": "延乌郎与细乌女",
            "th": "ยอนโอรังกับเซโอนยอ",
            "vi": "Yeonorang và Seo-nyeo",
        },
        "summary": {
            "ko": "바위를 타고 바다를 건넌 부부, 신라의 해와 달을 되찾다",
            "en": "A couple carried across the sea on a rock — how Silla lost, and won back, its sun and moon",
            "ja": "岩に乗って海を渡った夫婦 — 新羅が失った太陽と月を取り戻した話",
            "zh": "乘着岩石渡海的夫妻——新罗失而复得的太阳与月亮",
            "th": "คู่สามีภรรยาที่ข้ามทะเลด้วยก้อนหิน — เรื่องราวการสูญเสียและได้คืนดวงอาทิตย์กับดวงจันทร์ของอาณาจักรชิลลา",
            "vi": "Cặp vợ chồng vượt biển trên một tảng đá — câu chuyện Silla mất rồi lấy lại mặt trời và mặt trăng",
        },
        "text": {
            "ko": (
                "신라 동해안 마을에 연오랑과 세오녀라는 부부가 살았습니다. 어느 날 "
                "연오랑이 바닷가에서 미역을 따고 있는데, 갑자기 바위 하나가 그를 태우고 "
                "바다 건너 일본으로 실어갔습니다. 그곳 사람들은 연오랑을 범상치 않은 "
                "인물로 여겨 왕으로 삼았습니다.\n\n"
                "남편을 찾아 나선 세오녀는 바닷가에 남겨진 그의 신발을 발견하고 바위에 "
                "올라섰다가, 그녀 역시 같은 바위에 실려 일본으로 건너가 왕비가 "
                "되었습니다. 그런데 두 사람이 신라를 떠나자 신라의 해와 달이 빛을 "
                "잃어버렸습니다.\n\n"
                "놀란 신라 조정은 일본으로 사신을 보냈고, 세오녀는 자신이 짠 고운 "
                "비단을 건네며 하늘에 제사를 지내라고 일러주었습니다. 그대로 하자 "
                "신라에 다시 빛이 돌아왔고, 그 제사를 지낸 곳은 오늘날 포항 지역의 "
                "'영일(迎日)', 즉 '해를 맞이하다'라는 지명으로 남아 있습니다."
            ),
            "en": (
                "In a village on Silla's east coast lived a couple named Yeonorang "
                "and Seo-nyeo. One day, while Yeonorang was gathering seaweed by the "
                "shore, a rock suddenly rose up and carried him across the sea to "
                "Japan. The people there saw him as no ordinary man and made him their "
                "king.\n\n"
                "Searching for her husband, Seo-nyeo found his shoes left on the shore "
                "and stepped onto the same rock — which carried her to Japan as well, "
                "where she became queen. But once the couple left Silla, the sun and "
                "moon there lost their light.\n\n"
                "Alarmed, the Silla court sent an envoy to Japan. Seo-nyeo gave them "
                "silk she had woven herself and told them to hold a ritual to the "
                "heavens with it. When they did, light returned to Silla. The site of "
                "that ritual is remembered today in the place name \"Yeongil\" — "
                "literally \"welcoming the sun\" — in the present-day Pohang area."
            ),
            "ja": (
                "新羅の東海岸の村に、延烏郎と細烏女という夫婦が暮らしていました。"
                "ある日、延烏郎が浜辺でわかめを採っていると、突然一つの岩が彼を乗せて"
                "海の向こう、日本まで運んでいきました。そこの人々は彼をただ者ではない"
                "と考え、王に迎えました。\n\n"
                "夫を探しに出た細烏女は、浜辺に残された彼の履物を見つけて岩に乗った"
                "ところ、彼女もまた同じ岩に運ばれて日本へ渡り、王妃になりました。"
                "ところが二人が新羅を去ると、新羅の太陽と月が光を失ってしまいました。"
                "\n\n"
                "驚いた新羅の朝廷は日本へ使者を送りました。細烏女は自ら織った上質な"
                "絹を渡し、それを使って天に祭りを行うようにと告げました。その通りに"
                "すると新羅に再び光が戻り、その祭りを行った場所は今日でも浦項(ポハン)"
                "地域に「迎日(ヨンイル、日を迎える)」という地名として残っています。"
            ),
            "zh": (
                "新罗东海岸的一个村庄里,住着一对名叫延乌郎与细乌女的夫妻。一天,"
                "延乌郎正在海边采海带,忽然一块岩石托着他渡海去了日本。当地人认为他"
                "绝非凡人,便拥立他为王。\n\n"
                "细乌女出门寻找丈夫,发现他留在岸边的鞋子,踩上了同一块岩石,结果也"
                "被带到了日本,成为王后。然而,两人离开新罗之后,新罗的太阳和月亮竟然"
                "失去了光芒。\n\n"
                "新罗朝廷大为震惊,派使者前往日本。细乌女将自己亲手织的细绢交给使者,"
                "并叮嘱他们用这块绢向上天举行祭祀。照做之后,新罗重新恢复了光明。举行"
                "祭祀的那个地方,如今在浦项一带仍留有\"迎日\"(意为\"迎接太阳\")这一"
                "地名。"
            ),
            "th": (
                "ในหมู่บ้านชายฝั่งตะวันออกของอาณาจักรชิลลา มีสามีภรรยาคู่หนึ่งชื่อ"
                "ยอนโอรังกับเซโอนยอ วันหนึ่งขณะที่ยอนโอรังกำลังเก็บสาหร่ายทะเลอยู่ที่"
                "ชายหาด จู่ๆ ก้อนหินก้อนหนึ่งก็พาเขาข้ามทะเลไปยังญี่ปุ่น ผู้คนที่นั่น"
                "เห็นว่าเขาไม่ใช่คนธรรมดา จึงแต่งตั้งให้เขาเป็นกษัตริย์\n\n"
                "เซโอนยอออกตามหาสามี พบรองเท้าที่เขาทิ้งไว้บนชายหาด เมื่อเธอก้าวขึ้นไป"
                "บนก้อนหินก้อนเดียวกัน มันก็พาเธอข้ามไปยังญี่ปุ่นเช่นกัน และเธอได้เป็น"
                "ราชินี แต่เมื่อทั้งสองจากอาณาจักรชิลลาไปแล้ว ดวงอาทิตย์และดวงจันทร์ของ"
                "ชิลลากลับสูญเสียแสงสว่างไป\n\n"
                "ราชสำนักชิลลาตกใจ จึงส่งทูตไปยังญี่ปุ่น เซโอนยอมอบผ้าไหมเนื้อดีที่เธอ"
                "ทอเองให้ทูต พร้อมบอกให้นำไปประกอบพิธีบวงสรวงฟ้า เมื่อทำตามนั้น แสงสว่าง"
                "ก็กลับคืนสู่ชิลลาอีกครั้ง สถานที่ประกอบพิธีนั้นยังคงเหลือเป็นชื่อสถานที่ "
                "\"ย็องอิล\" (แปลว่า \"ต้อนรับดวงอาทิตย์\") ในเขตโพฮังปัจจุบัน"
            ),
            "vi": (
                "Tại một ngôi làng ven biển phía đông của Silla, có một cặp vợ chồng "
                "tên Yeonorang và Seo-nyeo. Một hôm, khi Yeonorang đang hái rong biển "
                "ở bờ biển, một tảng đá bỗng nhiên chở anh vượt biển sang Nhật Bản. "
                "Người dân nơi đó cho rằng anh không phải người thường nên đã tôn anh "
                "làm vua.\n\n"
                "Đi tìm chồng, Seo-nyeo tìm thấy đôi giày anh để lại trên bờ biển, "
                "bước lên cùng tảng đá đó, và cô cũng được đưa sang Nhật Bản, trở "
                "thành hoàng hậu. Nhưng khi cả hai rời khỏi Silla, mặt trời và mặt "
                "trăng ở Silla đột nhiên mất đi ánh sáng.\n\n"
                "Triều đình Silla hoảng hốt, liền cử sứ giả sang Nhật Bản. Seo-nyeo "
                "trao cho sứ giả tấm lụa quý do chính tay mình dệt, và dặn họ dùng nó "
                "để làm lễ tế trời. Làm theo lời đó, ánh sáng đã trở lại với Silla. "
                "Nơi diễn ra buổi lễ ấy ngày nay vẫn còn được lưu lại qua địa danh "
                "\"Yeongil\" — nghĩa là \"đón mặt trời\" — thuộc khu vực Pohang ngày "
                "nay."
            ),
        },
    },
    "bari_gongju": {
        "order": 15,
        "free": False,
        "category": "folktale",
        "title": {
            "ko": "바리공주",
            "en": "Princess Bari",
            "ja": "バリ公主",
            "zh": "巴里公主",
            "th": "เจ้าหญิงบารี",
            "vi": "Công chúa Bari",
        },
        "summary": {
            "ko": "일곱째 딸로 버려졌지만, 저승에서 생명수를 가져와 아버지를 살린 이야기",
            "en": "Abandoned as a seventh daughter, she crossed into the underworld to bring back the water of life and save her father",
            "ja": "七番目の娘として捨てられながらも、あの世から命の水を持ち帰り父を救った話",
            "zh": "身为第七个女儿被抛弃,却从阴间取回生命之水救回父亲的故事",
            "th": "ถูกทอดทิ้งในฐานะธิดาคนที่เจ็ด แต่เดินทางสู่ยมโลกเพื่อนำน้ำอมฤตกลับมาช่วยชีวิตพระบิดา",
            "vi": "Bị bỏ rơi vì là con gái thứ bảy, nhưng đã băng qua âm phủ mang nước trường sinh về cứu cha",
        },
        "text": {
            "ko": (
                "옛날 한 나라의 왕에게는 딸만 일곱이 태어났습니다. 아들을 원했던 왕은 "
                "일곱째 딸이 태어나자 크게 실망해 아이를 버리라고 명했고, 그렇게 "
                "바리공주는 태어나자마자 버려졌습니다.\n\n"
                "세월이 흘러 왕이 큰 병에 걸렸는데, 그 병을 고치려면 저승 서쪽 끝에 "
                "있는 생명수를 구해와야 했습니다. 곱게 자란 여섯 언니는 모두 위험한 "
                "길을 거부했지만, 자신을 버린 아버지임에도 바리공주는 그 길을 "
                "자청했습니다. 저승으로 가는 길에서 생명수를 지키는 이와 여러 해를 "
                "함께 살며 아이를 낳아준 뒤에야 비로소 물을 얻을 수 있었습니다.\n\n"
                "바리공주는 마침내 생명수를 가지고 돌아와 아버지를 살려냈습니다. 이 "
                "이야기는 지금도 한국 무속 신화의 근원으로 전해지며, 바리공주는 죽은 "
                "이의 영혼을 저승으로 인도하는 신으로 모셔져 오늘날 '진오귀굿' 같은 "
                "굿에서 여전히 불려지고 있습니다."
            ),
            "en": (
                "Long ago, a king had seven daughters and no sons. Bitterly "
                "disappointed when his seventh child turned out to be a girl, he "
                "ordered the newborn abandoned — and so Princess Bari was cast away "
                "the moment she was born.\n\n"
                "Years later, the king fell gravely ill, and the only cure was the "
                "water of life, kept at the far western edge of the underworld. All "
                "six of Bari's sisters, raised in comfort, refused the dangerous "
                "journey — but Bari, despite everything, volunteered to go. On the "
                "way, she lived for years with the guardian of the spring and bore "
                "his children before she was finally given the water.\n\n"
                "Bari returned with the water of life and saved her father. Her "
                "story is remembered today as the origin myth of Korean shamanism: "
                "she is honored as the goddess who guides the souls of the dead into "
                "the afterlife, and she is still invoked in rites like Jinogwi-gut, "
                "held for the deceased."
            ),
            "ja": (
                "昔、ある国の王には七人の娘だけが生まれ、息子はいませんでした。七番目の"
                "子も娘だったことに深く落胆した王は、生まれたばかりのその子を捨てる"
                "よう命じ、バリ公主はこうして生まれてすぐに捨てられました。\n\n"
                "歳月が流れ、王が重い病にかかりました。その病を治すには、あの世の西の"
                "果てにある命の水が必要でした。何不自由なく育った六人の姉たちは皆、"
                "危険な旅を拒みましたが、自分を捨てた父であるにもかかわらず、バリ公主は"
                "その旅を自ら申し出ました。あの世へ向かう道中、水の番人のもとで何年も"
                "暮らし子を産んでから、ようやく水を手に入れることができました。\n\n"
                "バリ公主はついに命の水を持ち帰り、父を救いました。この物語は今も韓国の"
                "シャーマニズム(巫俗)の起源神話として伝えられ、バリ公主は死者の魂を"
                "あの世へ導く女神として祀られ、「チノグィグッ」のような死者のための"
                "儀式で今なお呼び出されています。"
            ),
            "zh": (
                "从前,一位国王只有七个女儿,没有儿子。第七个孩子出生时又是女儿,国王"
                "大失所望,下令将婴儿遗弃——巴里公主就这样一出生便被抛弃了。\n\n"
                "多年以后,国王身患重病,唯有取回藏在阴间最西端的生命之水才能医治。"
                "养尊处优的六个姐姐都不肯踏上这条险途,唯独巴里公主——尽管是被父亲"
                "抛弃的女儿——主动请缨前往。在通往阴间的路上,她与看守泉水之人共同"
                "生活多年并育有子女,才终于得到了那泉水。\n\n"
                "巴里公主最终带着生命之水归来,救活了父亲。这个故事至今被视为韩国"
                "巫俗信仰的起源神话:巴里公主被奉为引导亡魂前往阴间的女神,在如"
                "\"进魂祭\"这类超度亡灵的仪式中,至今仍会被请出、祈请。"
            ),
            "th": (
                "กาลครั้งหนึ่งนานมาแล้ว กษัตริย์องค์หนึ่งมีธิดาเจ็ดองค์แต่ไม่มีโอรสเลย "
                "เมื่อธิดาองค์ที่เจ็ดเกิดมาก็ยังเป็นผู้หญิงอีก พระองค์ทรงผิดหวังอย่างมาก"
                "จนสั่งให้ทอดทิ้งทารกนั้น เจ้าหญิงบารีจึงถูกทอดทิ้งตั้งแต่แรกเกิด\n\n"
                "หลายปีต่อมา กษัตริย์ทรงประชวรหนัก ยาเดียวที่จะรักษาได้คือน้ำอมฤตที่อยู่"
                "สุดขอบตะวันตกของยมโลก พี่สาวทั้งหกที่เติบโตมาอย่างสุขสบายต่างปฏิเสธ"
                "การเดินทางอันตรายนี้ แต่บารี แม้จะถูกพระบิดาทอดทิ้ง ก็อาสาออกเดินทางเอง "
                "ระหว่างทางสู่ยมโลก เธอต้องอยู่กินกับผู้เฝ้าน้ำพุศักดิ์สิทธิ์นานหลายปีและ"
                "มีบุตรด้วยกัน ก่อนจะได้รับน้ำอมฤตนั้นมาในที่สุด\n\n"
                "เจ้าหญิงบารีนำน้ำอมฤตกลับมาช่วยชีวิตพระบิดาได้สำเร็จ เรื่องราวนี้ยังคง"
                "ถูกเล่าขานในฐานะตำนานต้นกำเนิดของลัทธิหมอผีเกาหลี โดยเจ้าหญิงบารีได้รับ"
                "การเคารพในฐานะเทพีผู้นำทางดวงวิญญาณผู้ล่วงลับสู่ปรโลก และยังคงถูกอัญเชิญ"
                "ในพิธีกรรมอย่าง \"จินอกวีกุต\" ที่จัดขึ้นเพื่อผู้เสียชีวิตจนถึงทุกวันนี้"
            ),
            "vi": (
                "Ngày xưa, có một vị vua sinh được bảy người con gái mà không có con "
                "trai nào. Thất vọng nặng nề khi đứa con thứ bảy lại là con gái, nhà "
                "vua ra lệnh bỏ rơi đứa trẻ sơ sinh — và công chúa Bari đã bị bỏ rơi "
                "ngay từ khi vừa chào đời.\n\n"
                "Nhiều năm sau, nhà vua lâm bệnh nặng, chỉ có nước trường sinh nơi tận "
                "cùng phía tây âm phủ mới có thể chữa khỏi. Sáu người chị được nuôi "
                "dưỡng đầy đủ đều từ chối chuyến đi nguy hiểm ấy, nhưng Bari — dù bị "
                "chính cha mình ruồng bỏ — vẫn tình nguyện lên đường. Trên đường đến "
                "âm phủ, nàng phải sống nhiều năm cùng người canh giữ dòng suối thiêng "
                "và sinh con cho ông ta, rồi mới được trao cho nước trường sinh.\n\n"
                "Công chúa Bari cuối cùng mang nước trường sinh trở về, cứu sống cha "
                "mình. Câu chuyện này ngày nay vẫn được xem là huyền thoại khởi nguồn "
                "của tín ngưỡng saman giáo Hàn Quốc: Bari được tôn làm nữ thần dẫn dắt "
                "linh hồn người chết sang thế giới bên kia, và vẫn được thỉnh cầu "
                "trong các nghi lễ như \"Jinogwi-gut\" tổ chức cho người đã khuất cho "
                "đến ngày nay."
            ),
        },
    },
    "arang": {
        "order": 16,
        "free": False,
        "category": "folktale",
        "title": {
            "ko": "아랑",
            "en": "Arang",
            "ja": "阿娘(アラン)",
            "zh": "阿娘",
            "th": "อารัง",
            "vi": "Arang",
        },
        "summary": {
            "ko": "억울한 죽음의 진실을 밝혀낸, 밀양에 전해오는 여인의 이야기",
            "en": "A legend from Miryang about uncovering the truth behind a woman's unjust death",
            "ja": "理不尽な死の真実を明らかにした、密陽(ミリャン)に伝わる女性の話",
            "zh": "揭开一桩冤死真相——密阳流传至今的女子传说",
            "th": "ตำนานจากเมืองมิรยังว่าด้วยการเปิดเผยความจริงเบื้องหลังการตายอย่างอยุติธรรมของหญิงสาวคนหนึ่ง",
            "vi": "Truyền thuyết ở Miryang về việc phơi bày sự thật đằng sau một cái chết oan uổng",
        },
        "text": {
            "ko": (
                "조선 시대 밀양 부사의 딸 아랑은 정숙하고 아름답기로 소문난 여인이었"
                "습니다. 그런데 그녀를 흠모하던 관아의 하인이 겁탈을 시도하다 거부당하자"
                " 그녀를 살해하고 시신을 숨겼습니다. 사람들은 영문도 모른 채 아랑이 "
                "부정한 짓을 저지르고 도망쳤다고 수군거렸습니다.\n\n"
                "그날 이후 밀양에 새로 부임하는 부사마다 한밤중에 나타난 여인의 혼령을 "
                "보고 놀라 죽는 일이 계속되었습니다. 아무도 그 이유를 알지 못한 채 "
                "밀양 부사 자리는 아무도 가려 하지 않는 자리가 되었습니다.\n\n"
                "그러던 어느 날, 담대한 새 부사가 부임해 혼령의 이야기를 끝까지 "
                "들어주었습니다. 아랑은 비로소 자신의 억울한 죽음을 알렸고, 진범이 "
                "밝혀져 벌을 받으면서 그녀의 누명도 씻겼습니다. 오늘날 밀양에는 아랑을 "
                "기리는 '아랑각'이 세워져 있고, 해마다 그녀를 추모하는 '아랑제'가 "
                "열립니다."
            ),
            "en": (
                "In the Joseon era, Arang, the daughter of Miryang's magistrate, was "
                "known for her virtue and beauty. A servant at the government office, "
                "infatuated with her, tried to assault her; when she refused, he "
                "murdered her and hid her body. Not knowing the truth, people "
                "whispered that she had disgraced herself and fled.\n\n"
                "From then on, every new magistrate appointed to Miryang would see a "
                "woman's ghost appear in the night — and die of fright before she "
                "could speak. No one understood why, until the post became one nobody "
                "wanted to take.\n\n"
                "Then one day, a fearless new magistrate arrived and stayed to hear "
                "her out. Arang finally revealed the truth of her unjust death; the "
                "real culprit was caught and punished, and her name was cleared. "
                "Today, a shrine called Arang-gak stands in Miryang in her honor, and "
                "the city still holds the Arang Festival every year in her memory."
            ),
            "ja": (
                "朝鮮時代、密陽の府使(地方官)の娘アランは、貞淑で美しいことで評判の"
                "女性でした。ところが彼女に思いを寄せていた官庁の下男が凌辱しようとして"
                "拒まれ、逆上して彼女を殺害し、遺体を隠しました。事情を知らない人々は、"
                "アランが不貞を働いて逃げたのだと噂しました。\n\n"
                "それ以来、密陽に新しく赴任する府使は皆、夜中に現れる女性の霊を目にして"
                "恐怖のあまり命を落とすということが続きました。誰もその理由が分からない"
                "まま、密陽の府使の座は誰も就きたがらない役職になってしまいました。\n\n"
                "そんなある日、大胆な新しい府使が赴任し、その霊の話を最後まで聞き"
                "届けました。アランはようやく自分の理不尽な死を訴えることができ、真犯人"
                "が明らかになって罰を受け、彼女の汚名も晴れました。今日、密陽には彼女を"
                "祀る「阿娘閣」が建てられ、毎年彼女を偲ぶ「阿娘祭」が開かれています。"
            ),
            "zh": (
                "朝鲜时代,密阳府使之女阿娘以贞洁美丽闻名。官衙中一名对她心怀不轨的"
                "仆役企图强暴她,遭到拒绝后竟将她杀害并藏匿尸体。不明真相的人们只以为"
                "阿娘做了见不得人的事而逃走了。\n\n"
                "从那以后,每一任新赴密阳上任的府使,都会在深夜看见一名女子的亡魂出现,"
                "吓得当场丧命。没有人知道原因,密阳府使一职渐渐成了无人愿意接任的差事。"
                "\n\n"
                "直到有一天,一位胆识过人的新任府使到任,静静听完了亡魂的诉说。阿娘"
                "终于得以诉说自己的冤屈,真凶因此落网伏法,她的清白也得以昭雪。如今"
                "密阳建有\"阿娘阁\"以纪念她,当地每年仍会举办\"阿娘祭\"来悼念她。"
            ),
            "th": (
                "ในยุคโชซอน อารัง ธิดาของเจ้าเมืองมิรยัง เป็นที่รู้จักในเรื่องความ"
                "บริสุทธิ์และความงาม แต่คนรับใช้ในจวนที่หลงรักเธอพยายามข่มขืนเธอ เมื่อถูก"
                "ปฏิเสธเขาจึงฆ่าเธอและซ่อนศพ ผู้คนที่ไม่รู้ความจริงพากันซุบซิบว่าอารัง"
                "คงทำเรื่องเสื่อมเสียแล้วหลบหนีไป\n\n"
                "นับแต่นั้นมา เจ้าเมืองมิรยังคนใหม่ทุกคนที่มารับตำแหน่งจะเห็นวิญญาณหญิง"
                "สาวปรากฏตัวกลางดึกและตกใจจนเสียชีวิต ไม่มีใครรู้สาเหตุ จนตำแหน่งเจ้า"
                "เมืองมิรยังกลายเป็นตำแหน่งที่ไม่มีใครอยากรับ\n\n"
                "จนกระทั่งวันหนึ่ง เจ้าเมืองคนใหม่ผู้กล้าหาญมารับตำแหน่งและนั่งฟังเรื่องราว"
                "ของวิญญาณนั้นจนจบ อารังจึงได้เปิดเผยความอยุติธรรมในความตายของเธอในที่สุด "
                "ฆาตกรตัวจริงถูกจับกุมและลงโทษ ชื่อเสียงของเธอก็ได้รับการล้างมลทิน "
                "ปัจจุบันเมืองมิรยังมีศาล \"อารังกัก\" สร้างขึ้นเพื่อรำลึกถึงเธอ และมีการจัด"
                "งาน \"เทศกาลอารัง\" ทุกปีเพื่อระลึกถึงเธอ"
            ),
            "vi": (
                "Vào thời Joseon, Arang, con gái của quan huyện Miryang, nổi tiếng là "
                "người trinh tiết và xinh đẹp. Một người hầu trong nha môn say mê nàng "
                "đã tìm cách cưỡng bức, bị từ chối liền sát hại nàng và giấu xác. "
                "Không biết sự thật, người đời đồn rằng Arang đã làm điều ô nhục rồi "
                "bỏ trốn.\n\n"
                "Từ đó về sau, mỗi vị quan huyện mới nhậm chức ở Miryang đều nhìn thấy "
                "hồn ma một người phụ nữ xuất hiện lúc nửa đêm và chết vì sợ hãi trước "
                "khi nàng kịp nói. Không ai hiểu vì sao, đến mức chức quan huyện "
                "Miryang trở thành vị trí không ai muốn nhận.\n\n"
                "Rồi một ngày, một vị quan huyện mới đầy can đảm đến nhậm chức và ở "
                "lại lắng nghe trọn câu chuyện của hồn ma. Arang cuối cùng đã có thể "
                "tố cáo cái chết oan uổng của mình; kẻ thủ ác thực sự bị bắt và trừng "
                "trị, danh dự của nàng cũng được minh oan. Ngày nay, đền \"Arang-gak\" "
                "được dựng lên ở Miryang để tưởng nhớ nàng, và hằng năm nơi đây vẫn tổ "
                "chức \"Lễ hội Arang\" để tưởng niệm nàng."
            ),
        },
    },
    "seollal": {
        "order": 17,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "설날",
            "en": "Seollal (Lunar New Year)",
            "ja": "ソルラル(旧正月)",
            "zh": "설날(韩国新年)",
            "th": "ซอลลัล (วันปีใหม่ทางจันทรคติ)",
            "vi": "Seollal (Tết Nguyên đán)",
        },
        "summary": {
            "ko": "온 가족이 모여 새해를 맞는 날 — 한국에서 가장 큰 명절",
            "en": "The day the whole family gathers to greet the new year — Korea's biggest holiday",
            "ja": "家族みんなで新年を迎える日 — 韓国最大の名節",
            "zh": "全家团聚迎接新年的日子——韩国最重要的传统节日",
            "th": "วันที่ทั้งครอบครัวมารวมตัวต้อนรับปีใหม่ — เทศกาลใหญ่ที่สุดของเกาหลี",
            "vi": "Ngày cả gia đình sum họp đón năm mới — ngày lễ lớn nhất của Hàn Quốc",
        },
        "text": {
            "ko": (
                "음력 1월 1일인 설날은 추석과 함께 한국에서 가장 큰 명절입니다. 이날이 "
                "다가오면 전국 곳곳에서 고향으로 향하는 '민족 대이동'이 일어날 만큼, 온 "
                "가족이 한자리에 모이는 것이 가장 중요한 풍습입니다.\n\n"
                "설날 아침에는 조상님께 음식을 올리는 차례를 지내고, 그 후 아랫사람이 "
                "윗어른께 큰절을 올리는 '세배'를 합니다. 세배를 받은 어른은 덕담과 함께 "
                "세뱃돈을 건네줍니다. 그리고 온 가족이 떡국을 한 그릇씩 먹는데, 떡국을 "
                "먹어야 비로소 나이를 한 살 더 먹는다는 말이 있을 만큼 상징적인 "
                "음식입니다.\n\n"
                "식사 후에는 윷놀이 같은 전통 놀이를 함께 즐기고, 한복을 곱게 차려입기도 "
                "합니다. 시대가 변해도 온 가족이 모여 새해를 맞이하는 설날의 풍습은 "
                "지금도 한국인들의 삶 속에 깊이 자리 잡고 있습니다."
            ),
            "en": (
                "Seollal, the first day of the lunar new year, is — along with "
                "Chuseok — one of Korea's two biggest holidays. As the day "
                "approaches, roads across the country fill with people heading to "
                "their hometowns, in what's sometimes called the \"great national "
                "migration.\"\n\n"
                "On the morning of Seollal, families hold a memorial rite called "
                "charye to honor their ancestors, and then younger members perform "
                "sebae — a deep, formal bow to their elders. In return, the elders "
                "offer good wishes and New Year's money. Everyone then shares a bowl "
                "of tteokguk, rice cake soup — so central to the day that there's a "
                "saying: you're not officially a year older until you've eaten "
                "it.\n\n"
                "After the meal, families often play traditional games like yutnori "
                "together, and some dress in hanbok for the occasion. Even as times "
                "change, the custom of the whole family coming together to welcome "
                "the new year remains deeply woven into Korean life."
            ),
            "ja": (
                "旧暦1月1日のソルラルは、秋夕(チュソク)と並んで韓国最大の名節です。"
                "この日が近づくと全国で故郷へ向かう「民族大移動」が起きるほど、家族"
                "一同が一つに集まることが最も大切な習わしとされています。\n\n"
                "ソルラルの朝には先祖に食事を捧げる「茶礼(チャレ)」を行い、その後"
                "目下の者が目上の人に深く頭を下げる「歳拝(セベ)」をします。歳拝を"
                "受けた大人はお祝いの言葉とともにお年玉を渡します。そして家族みんなで"
                "トックク(お雑煮)を一杯ずつ食べますが、これを食べて初めて一つ歳を取る"
                "と言われるほど象徴的な料理です。\n\n"
                "食事の後にはユンノリのような伝統遊びを一緒に楽しみ、韓服を着飾ることも"
                "あります。時代が変わっても、家族みんなで集まり新年を迎えるソルラルの"
                "習わしは、今も韓国人の暮らしに深く根付いています。"
            ),
            "zh": (
                "阴历正月初一的설날(Seollal),与秋夕并称韩国最重要的两大传统节日。"
                "临近这一天,全国各地都会出现返乡过节的\"民族大迁徙\"景象,阖家团聚是"
                "这一天最重要的习俗。\n\n"
                "설날早晨,家家户户都会举行祭祖仪式\"茶礼\",随后晚辈向长辈行大礼——"
                "\"岁拜\"。接受岁拜的长辈会送上祝福的话语和压岁钱。全家人还会一起吃一"
                "碗年糕汤,据说吃了这碗汤才算真正长了一岁,是极具象征意义的食物。\n\n"
                "用餐之后,一家人常会一起玩尤茨游戏等传统游戏,有时还会穿上韩服。时代"
                "虽变,阖家团聚共迎新年的习俗至今仍深深扎根于韩国人的生活之中。"
            ),
            "th": (
                "ซอลลัล วันขึ้นปีใหม่ทางจันทรคติ เป็นหนึ่งในสองเทศกาลใหญ่ที่สุดของเกาหลี"
                "คู่กับชูซอก เมื่อใกล้ถึงวันนี้ ถนนทั่วประเทศจะเต็มไปด้วยผู้คนที่เดินทาง"
                "กลับบ้านเกิด จนถูกเรียกว่า \"การอพยพครั้งใหญ่ของชาติ\" การที่ทั้ง"
                "ครอบครัวได้มารวมตัวกันจึงเป็นธรรมเนียมที่สำคัญที่สุดของวันนี้\n\n"
                "เช้าวันซอลลัล ครอบครัวจะประกอบพิธี \"ชารเย\" เพื่อรำลึกถึงบรรพบุรุษ "
                "จากนั้นผู้น้อยจะทำ \"เซแบ\" คือการโค้งคำนับอย่างเป็นทางการต่อผู้ใหญ่ "
                "ผู้ใหญ่ที่ได้รับการคำนับจะให้พรและเงินขวัญถุงปีใหม่ตอบแทน จากนั้นทุกคน"
                "จะรับประทานท็อกกุก (ซุปเค้กข้าว) คนละถ้วย ซึ่งถือเป็นอาหารสำคัญมากจนมี"
                "คำกล่าวว่าต้องกินให้หมดถ้วยจึงจะถือว่าอายุเพิ่มขึ้นอีกหนึ่งปี\n\n"
                "หลังอาหาร ครอบครัวมักเล่นเกมดั้งเดิมอย่างยุทโนรีด้วยกัน และบางคนก็แต่ง"
                "กายด้วยฮันบกในโอกาสนี้ แม้กาลเวลาจะเปลี่ยนไป ธรรมเนียมที่ทั้งครอบครัวมา"
                "รวมตัวต้อนรับปีใหม่ในวันซอลลัลก็ยังคงฝังรากลึกอยู่ในวิถีชีวิตของคนเกาหลี"
                "จนถึงทุกวันนี้"
            ),
            "vi": (
                "Seollal, ngày đầu tiên của năm mới âm lịch, cùng với Chuseok là một "
                "trong hai ngày lễ lớn nhất Hàn Quốc. Khi ngày này đến gần, khắp cả "
                "nước diễn ra cảnh người người đổ về quê hương, đôi khi được gọi là "
                "\"cuộc đại di cư dân tộc\" — việc cả gia đình sum họp là phong tục "
                "quan trọng nhất của ngày này.\n\n"
                "Sáng Seollal, các gia đình tổ chức lễ cúng tổ tiên gọi là charye, sau "
                "đó con cháu thực hiện sebae — cúi lạy trang trọng trước người lớn "
                "tuổi. Đáp lại, người lớn gửi lời chúc tốt đẹp và tiền mừng tuổi. Cả "
                "nhà cùng ăn một bát tteokguk, canh bánh gạo — món ăn mang tính biểu "
                "tượng đến mức có câu nói rằng phải ăn xong bát này mới chính thức "
                "thêm một tuổi.\n\n"
                "Sau bữa ăn, gia đình thường cùng nhau chơi các trò chơi truyền thống "
                "như yutnori, và một số người mặc hanbok nhân dịp này. Dù thời đại có "
                "thay đổi, phong tục cả gia đình sum họp đón năm mới trong ngày "
                "Seollal vẫn ăn sâu trong đời sống của người Hàn Quốc."
            ),
        },
    },
    "chuseok": {
        "order": 18,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "추석",
            "en": "Chuseok",
            "ja": "秋夕(チュソク)",
            "zh": "秋夕",
            "th": "ชูซอก",
            "vi": "Chuseok",
        },
        "summary": {
            "ko": "풍성한 한가위, 보름달 아래 조상께 감사드리는 한국의 추수감사절",
            "en": "Korea's harvest festival — giving thanks to ancestors under a full autumn moon",
            "ja": "実り豊かな満月の下、祖先に感謝する韓国の収穫祭",
            "zh": "满月之下感恩先祖的韩国丰收节",
            "th": "เทศกาลเก็บเกี่ยวของเกาหลี — การขอบคุณบรรพบุรุษใต้แสงจันทร์เต็มดวงยามฤดูใบไม้ร่วง",
            "vi": "Lễ hội mùa gặt của Hàn Quốc — tạ ơn tổ tiên dưới ánh trăng rằm mùa thu",
        },
        "text": {
            "ko": (
                "음력 8월 15일인 추석은 한 해 농사의 결실에 감사하는 한국의 "
                "추수감사절로, 설날과 함께 한국의 2대 명절로 꼽힙니다. 이날 역시 전국의 "
                "도로가 고향으로 향하는 사람들로 가득 찹니다.\n\n"
                "추석 아침에는 그해 새로 거둔 곡식과 과일로 차례를 지내고, 성묘를 가서 "
                "조상의 산소를 돌보고 벌초를 합니다. 전날 밤에는 온 가족이 둘러앉아 "
                "반달 모양의 떡, 송편을 함께 빚는 것이 오래된 풍습입니다.\n\n"
                "\"더도 말고 덜도 말고 한가위만 같아라\"라는 말처럼, 추석은 풍요로움을 "
                "상징하는 명절이기도 합니다. 보름달이 뜬 밤이면 여성들이 손을 잡고 "
                "둥글게 돌며 노래하는 강강술래를 즐기던 풍습도 지금까지 전해지고 "
                "있습니다."
            ),
            "en": (
                "Chuseok, celebrated on the 15th day of the eighth lunar month, is "
                "Korea's harvest thanksgiving and, together with Seollal, one of its "
                "two biggest holidays. As with Seollal, the country's roads fill "
                "with people traveling home.\n\n"
                "On Chuseok morning, families hold a memorial rite with the year's "
                "freshly harvested grains and fruit, then visit and tend their "
                "ancestors' graves. The night before, it's an old custom for the "
                "whole family to sit together and shape songpyeon, half-moon-shaped "
                "rice cakes.\n\n"
                "There's a saying, \"May every day be like Chuseok\" — no more, no "
                "less — reflecting how the holiday symbolizes abundance. On nights "
                "with a full moon, women traditionally joined hands and danced in a "
                "circle while singing, a custom called ganggangsullae that is still "
                "performed today."
            ),
            "ja": (
                "旧暦8月15日のチュソクは、一年の農作物の実りに感謝する韓国の収穫祭で、"
                "ソルラルと並んで韓国の二大名節に数えられます。この日も全国の道路が"
                "故郷へ向かう人々でいっぱいになります。\n\n"
                "チュソクの朝にはその年新しく収穫した穀物や果物で茶礼を行い、お墓参りを"
                "して先祖の墓を手入れし、草刈りをします。前日の夜には家族みんなで半月形"
                "の餅、松餅(ソンピョン)を一緒に作るのが昔からの習わしです。\n\n"
                "「多くもなく少なくもなく、ちょうど秋夕のようであれ」という言葉がある"
                "ように、チュソクは豊かさを象徴する名節でもあります。満月の夜には女性"
                "たちが手をつないで輪になって歌い踊る「カンガンスルレ」という習わしも"
                "今日まで伝えられています。"
            ),
            "zh": (
                "阴历八月十五的秋夕,是韩国感恩一年农事丰收的节日,与설날并列为韩国两大"
                "传统节日。这一天,全国道路同样会挤满返乡的人潮。\n\n"
                "秋夕早晨,家人会用当年新收获的谷物和水果举行祭祖仪式\"茶礼\",随后前往"
                "扫墓,整修先人的坟茔、清除杂草。前一天夜里,全家人围坐在一起制作半月形"
                "的年糕\"松片\",是自古流传下来的习俗。\n\n"
                "韩国有句话说\"不多不少,恰似秋夕\",秋夕也因此象征着富足。每逢满月之"
                "夜,女子们手拉手围成圆圈载歌载舞的\"羌羌水月来\"习俗,也一直流传至今。"
            ),
            "th": (
                "ชูซอก ซึ่งจัดขึ้นในวันที่ 15 เดือน 8 ตามจันทรคติ เป็นเทศกาลขอบคุณการ"
                "เก็บเกี่ยวของเกาหลี และเป็นหนึ่งในสองเทศกาลใหญ่ที่สุดคู่กับซอลลัล "
                "เช่นเดียวกับซอลลัล ถนนทั่วประเทศจะเต็มไปด้วยผู้คนที่เดินทางกลับบ้านเกิด"
                "\n\n"
                "เช้าวันชูซอก ครอบครัวจะประกอบพิธี \"ชารเย\" ด้วยธัญพืชและผลไม้ที่เก็บ"
                "เกี่ยวใหม่ในปีนั้น จากนั้นไปเยี่ยมและดูแลหลุมฝังศพบรรพบุรุษ คืนก่อนหน้า"
                "นั้น เป็นธรรมเนียมเก่าแก่ที่ทั้งครอบครัวจะนั่งล้อมวงปั้นซงพยอน ขนมข้าว"
                "รูปพระจันทร์ครึ่งเสี้ยวด้วยกัน\n\n"
                "มีคำกล่าวว่า \"ขอให้ทุกวันเป็นเหมือนชูซอก ไม่มากไม่น้อย\" สะท้อนว่า"
                "เทศกาลนี้เป็นสัญลักษณ์ของความอุดมสมบูรณ์ ในคืนพระจันทร์เต็มดวง ผู้หญิง"
                "ในอดีตจะจับมือกันเป็นวงกลมร้องเพลงเต้นรำที่เรียกว่า \"คังคังซุลเล\" "
                "ซึ่งยังคงสืบทอดมาจนถึงทุกวันนี้"
            ),
            "vi": (
                "Chuseok, được tổ chức vào ngày 15 tháng 8 âm lịch, là lễ tạ ơn mùa "
                "màng của Hàn Quốc và cùng với Seollal là một trong hai ngày lễ lớn "
                "nhất. Cũng như Seollal, đường sá khắp cả nước lại chật kín người về "
                "quê.\n\n"
                "Sáng Chuseok, các gia đình tổ chức lễ cúng tổ tiên charye với ngũ cốc "
                "và hoa quả mới thu hoạch trong năm, sau đó đi tảo mộ, chăm sóc phần "
                "mộ tổ tiên. Đêm hôm trước, theo phong tục xưa, cả nhà quây quần cùng "
                "nhau nặn bánh songpyeon hình trăng khuyết.\n\n"
                "Có câu nói \"Ước gì ngày nào cũng như Chuseok, không hơn không kém\", "
                "phản ánh việc ngày lễ này tượng trưng cho sự sung túc. Vào những đêm "
                "trăng tròn, phụ nữ xưa thường nắm tay nhau nhảy múa thành vòng tròn "
                "và hát, gọi là ganggangsullae — phong tục vẫn còn được lưu giữ đến "
                "ngày nay."
            ),
        },
    },
    "gimjang": {
        "order": 19,
        "free": False,
        "category": "spirit",
        "title": {
            "ko": "김장",
            "en": "Gimjang",
            "ja": "キムジャン(越冬キムチ漬け)",
            "zh": "越冬泡菜",
            "th": "คิมจัง (การทำกิมจิสำหรับฤดูหนาว)",
            "vi": "Gimjang (Muối kim chi mùa đông)",
        },
        "summary": {
            "ko": "온 마을이 함께 겨울을 준비하는 김치 담그기 — 유네스코가 인정한 나눔의 문화",
            "en": "A whole village preparing kimchi for winter together — a communal culture recognized by UNESCO",
            "ja": "村ぐるみで冬支度をするキムチ漬け — ユネスコが認めた分かち合いの文化",
            "zh": "全村一起为过冬腌泡菜——被联合国教科文组织认定的分享文化",
            "th": "ทั้งหมู่บ้านร่วมมือเตรียมกิมจิไว้กินตลอดฤดูหนาว — วัฒนธรรมแห่งการแบ่งปันที่ยูเนสโกรับรอง",
            "vi": "Cả làng cùng nhau chuẩn bị kim chi cho mùa đông — nét văn hóa chia sẻ được UNESCO công nhận",
        },
        "text": {
            "ko": (
                "김장은 긴 겨울 동안 먹을 김치를 늦가을에서 초겨울 사이에 한꺼번에 "
                "대량으로 담그는 한국의 전통 풍습입니다. 혼자서는 손이 많이 가는 일이라, "
                "예로부터 가족과 이웃이 서로 돌아가며 일손을 돕는 '품앗이' 문화로 "
                "이어져 왔습니다.\n\n"
                "2013년, 유네스코는 이 김장 문화를 인류무형문화유산으로 등재했습니다. "
                "단순한 음식 보관법을 넘어, 이웃과 나누고 함께 일하는 공동체 정신이 "
                "담겨 있다는 점이 높이 평가받았습니다.\n\n"
                "오늘날에는 김치를 사 먹는 가정도 늘었지만, 김장철이 되면 가족과 마을 "
                "단위로 함께 김치를 담그는 행사는 여전히 곳곳에서 열립니다. 이 문화가 "
                "낳은 '김치냉장고' 역시 세계에서 유일하게 한국에만 있는, 김장을 위해 "
                "탄생한 독특한 가전제품입니다."
            ),
            "en": (
                "Gimjang is the Korean tradition of making a large batch of kimchi "
                "all at once in late autumn or early winter, enough to last through "
                "the cold months. Since it takes far too many hands to do alone, "
                "it's long been carried out through \"pumasi,\" a custom of families "
                "and neighbors taking turns helping each other.\n\n"
                "In 2013, UNESCO inscribed Gimjang culture on its Representative "
                "List of the Intangible Cultural Heritage of Humanity. What was "
                "recognized wasn't just a method of preserving food, but the spirit "
                "of community it embodies — neighbors sharing labor, and sharing the "
                "results.\n\n"
                "More households buy kimchi today, but community and family gimjang "
                "events are still held widely each winter. The tradition even gave "
                "rise to the kimchi refrigerator — an appliance found almost nowhere "
                "else in the world, invented specifically to keep gimjang kimchi at "
                "just the right temperature."
            ),
            "ja": (
                "キムジャンとは、長い冬の間食べるキムチを晩秋から初冬にかけて一度に"
                "大量に漬け込む韓国の伝統的な習わしです。一人ではとても手が回らないため"
                "、昔から家族や近所同士が順番に手伝い合う「プマシ」という文化として"
                "受け継がれてきました。\n\n"
                "2013年、ユネスコはこのキムジャン文化を人類無形文化遺産に登録しました。"
                "単なる保存食作りにとどまらず、隣人と分かち合い、共に働く共同体精神が"
                "込められている点が高く評価されました。\n\n"
                "今日ではキムチを買って食べる家庭も増えましたが、キムジャンの季節になる"
                "と家族や村単位で一緒にキムチを漬けるイベントは今も各地で開かれています"
                "。この文化から生まれた「キムチ冷蔵庫」も、キムジャンのキムチを最適な"
                "温度で保つために作られた、世界でも韓国にしかない独特の家電製品です。"
            ),
            "zh": (
                "김장是韩国的传统习俗,指在晚秋至初冬期间一次性腌制大量泡菜,以备漫长"
                "冬季食用。由于一个人很难独自完成,自古以来便形成了家人和邻里轮流互相"
                "帮忙的\"품앗이\"(互助)文化。\n\n"
                "2013年,联合国教科文组织将김장文化列入人类非物质文化遗产代表作名录。"
                "获得认可的不仅是一种食物保存方法,更是邻里分享、共同劳作所体现的社区"
                "精神。\n\n"
                "如今购买泡菜的家庭虽然增多,但每逢腌泡菜的季节,以家庭或村庄为单位一起"
                "腌制泡菜的活动依然在各地举行。由此文化衍生出的\"泡菜冰箱\",也是世界上"
                "唯一为保持泡菜腌制最佳温度而诞生的韩国独有家电产品。"
            ),
            "th": (
                "คิมจังคือธรรมเนียมของเกาหลีในการทำกิมจิปริมาณมากในคราวเดียวช่วงปลาย"
                "ฤดูใบไม้ร่วงถึงต้นฤดูหนาว เพื่อให้พอกินตลอดฤดูหนาวอันยาวนาน เนื่องจาก"
                "เป็นงานที่ต้องใช้แรงคนจำนวนมากเกินกว่าจะทำคนเดียวได้ จึงสืบทอดมาเป็น"
                "วัฒนธรรม \"พูมาชี\" ที่ครอบครัวและเพื่อนบ้านผลัดกันช่วยเหลือกัน\n\n"
                "ในปี ค.ศ. 2013 ยูเนสโกได้ขึ้นทะเบียนวัฒนธรรมคิมจังเป็นมรดกทางวัฒนธรรม"
                "ที่จับต้องไม่ได้ของมนุษยชาติ สิ่งที่ได้รับการยอมรับไม่ใช่แค่วิธีการถนอม"
                "อาหาร แต่คือจิตวิญญาณแห่งชุมชนที่สะท้อนผ่านการแบ่งปันและร่วมแรงร่วมใจกับ"
                "เพื่อนบ้าน\n\n"
                "ทุกวันนี้แม้ครอบครัวที่ซื้อกิมจิกินจะมีมากขึ้น แต่เมื่อถึงฤดูคิมจัง "
                "กิจกรรมทำกิมจิร่วมกันในระดับครอบครัวหรือหมู่บ้านก็ยังคงจัดขึ้นทั่วทุกแห่ง "
                "วัฒนธรรมนี้ยังก่อให้เกิด \"ตู้เย็นกิมจิ\" เครื่องใช้ไฟฟ้าที่มีเฉพาะใน"
                "เกาหลีเท่านั้นในโลก ซึ่งถูกคิดค้นขึ้นมาเพื่อรักษาอุณหภูมิที่เหมาะสม"
                "สำหรับกิมจิคิมจังโดยเฉพาะ"
            ),
            "vi": (
                "Gimjang là phong tục Hàn Quốc muối một lượng lớn kim chi cùng một "
                "lúc vào cuối thu đầu đông, đủ dùng cho suốt mùa đông dài. Vì công "
                "việc này đòi hỏi quá nhiều nhân lực để một mình có thể làm xuể, từ "
                "xưa nó đã được duy trì qua văn hóa \"pumasi\" — gia đình và hàng xóm "
                "luân phiên giúp đỡ lẫn nhau.\n\n"
                "Năm 2013, UNESCO đã đưa văn hóa Gimjang vào Danh sách Di sản Văn hóa "
                "Phi vật thể Đại diện của Nhân loại. Điều được công nhận không chỉ là "
                "một phương pháp bảo quản thực phẩm, mà còn là tinh thần cộng đồng "
                "thể hiện qua việc chia sẻ và cùng nhau lao động với hàng xóm.\n\n"
                "Ngày nay, dù ngày càng nhiều gia đình mua kim chi thay vì tự muối, "
                "nhưng cứ đến mùa gimjang, các sự kiện muối kim chi chung theo quy mô "
                "gia đình hay làng xóm vẫn được tổ chức khắp nơi. Nét văn hóa này còn "
                "sinh ra \"tủ lạnh kim chi\" — một thiết bị gia dụng chỉ có duy nhất ở "
                "Hàn Quốc trên thế giới, được phát minh riêng để giữ kim chi gimjang "
                "ở nhiệt độ thích hợp nhất."
            ),
        },
    },
}

FREE_STORY_KEY = "sun_moon_siblings"
UNLOCK_WAIT_HOURS = 24

FORTUNES: dict[str, dict[str, str]] = {
    "fortune_01": {"ko": "오늘은 낯선 골목에서 뜻밖의 맛집을 발견할 운이에요 🍜", "en": "Today you'll stumble on a hidden gem down an unfamiliar alley 🍜", "ja": "今日は見知らぬ路地で思わぬ名店を見つける運気です 🍜", "zh": "今天你会在陌生的小巷里发现一家意外的美食店 🍜", "th": "วันนี้คุณจะเจอร้านอร่อยโดยไม่คาดฝันในตรอกที่ไม่คุ้นเคย 🍜", "vi": "Hôm nay bạn sẽ tình cờ khám phá một quán ăn ngon bất ngờ trong một con hẻm lạ 🍜"},
    "fortune_02": {"ko": "작은 친절을 베풀면 곱절로 돌아오는 하루예요 🐯", "en": "A small kindness you give today comes back doubled 🐯", "ja": "今日は小さな親切が倍になって返ってくる日です 🐯", "zh": "今天你付出的一点小小善意会加倍回报给你 🐯", "th": "วันนี้ความใจดีเล็กๆ น้อยๆ ที่คุณให้จะย้อนกลับมาเป็นสองเท่า 🐯", "vi": "Hôm nay một hành động tử tế nhỏ bạn dành cho ai đó sẽ quay lại với bạn gấp đôi 🐯"},
    "fortune_03": {"ko": "망설이던 일을 시작하기 딱 좋은 날이에요 ✨", "en": "Today's a great day to finally start that thing you've been putting off ✨", "ja": "今日はためらっていたことを始めるのにぴったりの日です ✨", "zh": "今天正是开始那件你一直犹豫不决的事情的好日子 ✨", "th": "วันนี้เป็นวันที่ดีเยี่ยมที่จะเริ่มลงมือทำสิ่งที่คุณลังเลมาตลอด ✨", "vi": "Hôm nay là ngày tuyệt vời để bắt đầu điều mà bạn vẫn còn do dự ✨"},
    "fortune_04": {"ko": "오늘 만나는 사람과의 대화가 좋은 인연으로 이어질 거예요 🍀", "en": "A conversation today could grow into a good connection 🍀", "ja": "今日出会う人との会話が、良い縁につながるでしょう 🍀", "zh": "今天和某人的一次对话可能会发展成一段美好的缘分 🍀", "th": "บทสนทนากับใครสักคนวันนี้อาจกลายเป็นความสัมพันธ์ดีๆ 🍀", "vi": "Một cuộc trò chuyện hôm nay có thể phát triển thành một mối duyên tốt đẹp 🍀"},
    "fortune_05": {"ko": "지갑 사정이 넉넉해지는 좋은 소식이 있을 수 있어요 💰", "en": "Good financial news may come your way today 💰", "ja": "今日はお財布事情が潤う良い知らせが届くかもしれません 💰", "zh": "今天可能会有让你钱包更宽裕的好消息 💰", "th": "วันนี้อาจมีข่าวดีด้านการเงินที่ทำให้กระเป๋าสตางค์ของคุณอิ่มขึ้น 💰", "vi": "Hôm nay có thể có tin vui về tài chính giúp ví tiền của bạn rủng rỉnh hơn 💰"},
    "fortune_06": {"ko": "평소 안 가본 길로 가보면 재밌는 일이 생겨요 🗺️", "en": "Take a street you've never walked — something fun awaits 🗺️", "ja": "普段通らない道を歩いてみると、楽しいことが待っています 🗺️", "zh": "试着走一条你从没走过的路,会有有趣的事情等着你 🗺️", "th": "ลองเดินไปตามถนนที่ไม่เคยเดินมาก่อน จะมีเรื่องสนุกๆ รอคุณอยู่ 🗺️", "vi": "Hãy thử đi trên một con đường bạn chưa từng đi — điều thú vị đang chờ đón 🗺️"},
    "fortune_07": {"ko": "오늘은 실수해도 웃어넘길 수 있는 여유로운 날이에요 😄", "en": "Today, mistakes are easy to laugh off — stay relaxed 😄", "ja": "今日は失敗しても笑って流せる、余裕のある日です 😄", "zh": "今天即使犯了小错也能一笑置之,放轻松吧 😄", "th": "วันนี้ต่อให้ทำผิดพลาดก็หัวเราะปล่อยผ่านได้ง่ายๆ ผ่อนคลายไว้นะ 😄", "vi": "Hôm nay dù có mắc lỗi cũng dễ dàng cười xòa cho qua — cứ thoải mái nhé 😄"},
    "fortune_08": {"ko": "몸이 보내는 신호에 귀 기울이면 컨디션이 좋아져요 🌿", "en": "Listen to your body today and your energy will pick up 🌿", "ja": "今日は体が送るサインに耳を傾けると、調子が良くなります 🌿", "zh": "今天多留意身体发出的信号,精神状态会变好 🌿", "th": "วันนี้ถ้าฟังสัญญาณจากร่างกาย พลังงานของคุณจะดีขึ้น 🌿", "vi": "Hôm nay hãy lắng nghe cơ thể mình, năng lượng của bạn sẽ được cải thiện 🌿"},
    "fortune_09": {"ko": "오랜만에 연락한 사람에게서 반가운 소식이 와요 📩", "en": "Someone you haven't heard from in a while will bring good news 📩", "ja": "しばらく連絡のなかった人から嬉しい知らせが届きます 📩", "zh": "许久未联系的人会带来令人开心的消息 📩", "th": "คนที่ไม่ได้ติดต่อกันนานจะนำข่าวดีมาให้คุณ 📩", "vi": "Một người lâu ngày không liên lạc sẽ mang đến cho bạn tin vui 📩"},
    "fortune_10": {"ko": "오늘 산 물건이 두고두고 마음에 들 거예요 🛍️", "en": "Something you buy today will turn out to be a great find 🛍️", "ja": "今日買ったものは、ずっと気に入って使うことになりそうです 🛍️", "zh": "今天买的东西会成为你长久喜爱的好物 🛍️", "th": "ของที่คุณซื้อวันนี้จะกลายเป็นของที่คุณถูกใจไปอีกนาน 🛍️", "vi": "Món đồ bạn mua hôm nay sẽ là một phát hiện tuyệt vời mà bạn dùng mãi 🛍️"},
    "fortune_11": {"ko": "혼자만의 시간이 오늘따라 큰 힘이 되어줘요 🌙", "en": "Some quiet time alone will recharge you more than usual today 🌙", "ja": "今日はひとりの時間が、いつも以上に大きな力になってくれます 🌙", "zh": "今天独处的时光会比平时更能给你充电 🌙", "th": "วันนี้เวลาเงียบๆ ตามลำพังจะช่วยชาร์จพลังให้คุณมากกว่าปกติ 🌙", "vi": "Hôm nay một chút thời gian yên tĩnh một mình sẽ tiếp thêm năng lượng cho bạn nhiều hơn thường lệ 🌙"},
    "fortune_12": {"ko": "생각보다 빨리 일이 풀리는 하루예요 🎯", "en": "Things fall into place faster than you expect today 🎯", "ja": "今日は思ったより早く物事がうまく進む日です 🎯", "zh": "今天事情会比你想象中更快步入正轨 🎯", "th": "วันนี้ทุกอย่างจะลงตัวเร็วกว่าที่คุณคาดไว้ 🎯", "vi": "Hôm nay mọi việc sẽ suôn sẻ nhanh hơn bạn nghĩ 🎯"},
    "fortune_13": {"ko": "날씨 좋은 날 밖으로 나가면 기분이 확 풀려요 ☀️", "en": "Step outside on a nice day today — your mood will lift instantly ☀️", "ja": "天気の良い日に外に出ると、気分が一気に晴れやかになります ☀️", "zh": "趁天气好出去走走,心情会立刻变好 ☀️", "th": "ออกไปข้างนอกในวันที่อากาศดี อารมณ์จะดีขึ้นทันที ☀️", "vi": "Hãy bước ra ngoài vào ngày đẹp trời hôm nay — tâm trạng của bạn sẽ phấn chấn ngay lập tức ☀️"},
    "fortune_14": {"ko": "오늘 먹는 한 끼가 하루 전체를 기분 좋게 만들어요 🍚", "en": "One good meal today sets the tone for the whole day 🍚", "ja": "今日食べる一食が、一日全体を気持ちよくしてくれます 🍚", "zh": "今天吃的一顿好饭会让你一整天心情都很好 🍚", "th": "มื้ออาหารดีๆ มื้อหนึ่งวันนี้จะทำให้อารมณ์ดีไปทั้งวัน 🍚", "vi": "Một bữa ăn ngon hôm nay sẽ định hình tâm trạng tốt cho cả ngày 🍚"},
    "fortune_15": {"ko": "누군가에게 받은 도움을 오늘 갚게 될 기회가 생겨요 🤝", "en": "You'll get a chance to return a favor you owe someone 🤝", "ja": "誰かから受けた恩を、今日返す機会が訪れます 🤝", "zh": "今天你会有机会回报曾经欠下的一份人情 🤝", "th": "วันนี้คุณจะมีโอกาสตอบแทนบุญคุณที่เคยได้รับจากใครสักคน 🤝", "vi": "Hôm nay bạn sẽ có cơ hội đền đáp một ơn nghĩa mà bạn còn nợ ai đó 🤝"},
    "fortune_16": {"ko": "오늘 배운 한 마디가 여행을 훨씬 편하게 만들어줘요 🐯", "en": "One new phrase you learn today will make travel a lot easier 🐯", "ja": "今日覚えたひと言が、旅をずっと楽にしてくれます 🐯", "zh": "今天学会的一句话会让你的旅行轻松很多 🐯", "th": "ประโยคใหม่ที่คุณเรียนรู้วันนี้จะทำให้การเดินทางง่ายขึ้นมาก 🐯", "vi": "Một câu nói mới bạn học hôm nay sẽ giúp việc đi lại dễ dàng hơn nhiều 🐯"},
}


def get_today_fortune(device_id: str, lang: str = "en") -> dict[str, str]:
    """기기ID+날짜로 결정적 선택 — 같은 기기는 하루 종일 같은 운세를 봄."""
    seed = f"{device_id}:{date.today().isoformat()}"
    digest = hashlib.sha256(seed.encode()).hexdigest()
    keys = sorted(FORTUNES.keys())
    idx = int(digest, 16) % len(keys)
    key = keys[idx]
    entry = FORTUNES[key]
    return {"key": key, "text": entry.get(lang, entry["en"])}
