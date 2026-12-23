using UnityEngine;

namespace StarHanoi
{
    /// <summary>
    /// 全局配置：关卡、尺寸、配色、评分规则。
    /// 场景中的长度单位约定为“米”，平台顶面 y = 0.6，供桌顶面 y = 1.14。
    /// </summary>
    public static class GameConfig
    {
        public const int PegCount = 3;

        public static readonly int[] LevelDisks = { 3, 4, 5, 6 };
        public static readonly string[] LevelTitles = { "初试 · 三星", "进阶 · 四象", "挑战 · 五行", "传说 · 六合" };
        public static readonly string[] PegNames = { "甲 · 左柱", "乙 · 中柱", "丙 · 右柱" };

        public const float PlatformTopY = 0.6f;
        public const float AltarScale = 0.90f;
        public const float TableTopY = 1.37f;
        public const float PegSpacing = 1.55f;
        public const float DiskThickness = 0.19f;
        public const float PegHeight = 2.70f;

        public static Vector3 PegPosition(int index)
        {
            return new Vector3((index - 1) * PegSpacing, TableTopY, 0f);
        }

        public static Vector3 DiskRestPosition(int peg, int stackIndex)
        {
            return PegPosition(peg) + new Vector3(0f, 0.10f + stackIndex * DiskThickness, 0f);
        }

        public static float DiskRadius(int size, int total)
        {
            if (total <= 1) return 0.6f;
            return Mathf.Lerp(0.30f, 0.72f, (size - 1f) / (total - 1f));
        }

        public static int MinMoves(int disks) => (1 << disks) - 1;

        public static int Stars(int moves, int disks)
        {
            int min = MinMoves(disks);
            if (moves <= min) return 3;
            if (moves <= min + 2) return 2;
            return 1;
        }

        // ---- 配色 ----------------------------------------------------------
        public static readonly Color Gold = new Color(0.98f, 0.80f, 0.40f, 1f);
        public static readonly Color GoldDeep = new Color(0.72f, 0.52f, 0.18f, 1f);
        public static readonly Color Jade = new Color(0.42f, 0.86f, 0.70f, 1f);
        public static readonly Color Ink = new Color(0.035f, 0.055f, 0.095f, 1f);
        public static readonly Color Paper = new Color(0.88f, 0.91f, 0.96f, 1f);
        public static readonly Color Muted = new Color(0.62f, 0.69f, 0.80f, 1f);

        public static readonly Color[] DiskTints =
        {
            new Color(0.42f, 0.86f, 0.70f, 1f),   // 1 最小：翡翠
            new Color(0.55f, 0.78f, 0.95f, 1f),   // 2 青玉
            new Color(0.92f, 0.80f, 0.45f, 1f),   // 3 金
            new Color(0.90f, 0.55f, 0.45f, 1f),   // 4 珊瑚
            new Color(0.75f, 0.60f, 0.95f, 1f),   // 5 紫晶
            new Color(0.95f, 0.95f, 0.98f, 1f),   // 6 白玉
        };

        public static Color DiskTint(int size)
        {
            return DiskTints[(Mathf.Max(1, size) - 1) % DiskTints.Length];
        }
    }
}
