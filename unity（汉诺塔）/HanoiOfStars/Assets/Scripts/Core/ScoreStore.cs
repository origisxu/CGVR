using UnityEngine;

namespace StarHanoi
{
    /// <summary>关卡最佳成绩的本地存档（PlayerPrefs）。</summary>
    public static class ScoreStore
    {
        private const string Prefix = "StarHanoi.Best.";

        public static int GetBest(int level)
        {
            return PlayerPrefs.GetInt(Prefix + level, 0);
        }

        /// <summary>提交成绩；返回是否刷新了纪录。</summary>
        public static bool Submit(int level, int moves)
        {
            int best = GetBest(level);
            if (best == 0 || moves < best)
            {
                PlayerPrefs.SetInt(Prefix + level, moves);
                PlayerPrefs.Save();
                return true;
            }
            return false;
        }

        public static void ClearAll()
        {
            for (int i = 0; i < GameConfig.LevelDisks.Length; i++)
            {
                PlayerPrefs.DeleteKey(Prefix + i);
            }
            PlayerPrefs.Save();
        }
    }
}
