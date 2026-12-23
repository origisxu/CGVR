using System;
using System.Collections.Generic;

namespace StarHanoi
{
    /// <summary>
    /// 汉诺塔的纯逻辑模型（不依赖 Unity，便于单元测试与复用）。
    /// 约定：玉盘编号 1..DiskCount，1 最小；每个柱子的列表从底到顶排列。
    /// </summary>
    public class HanoiModel
    {
        public struct Move
        {
            public int From;
            public int To;
            public Move(int from, int to) { From = from; To = to; }
            public override string ToString() => $"{From}->{To}";
        }

        public int DiskCount { get; }
        private readonly List<int>[] _pegs;

        public HanoiModel(int diskCount)
        {
            if (diskCount < 1) throw new ArgumentOutOfRangeException(nameof(diskCount));
            DiskCount = diskCount;
            _pegs = new List<int>[GameConfig.PegCount];
            for (int i = 0; i < _pegs.Length; i++) _pegs[i] = new List<int>();
            Reset();
        }

        public void Reset()
        {
            for (int i = 0; i < _pegs.Length; i++) _pegs[i].Clear();
            for (int d = DiskCount; d >= 1; d--) _pegs[0].Add(d);
        }

        /// <summary>返回某个柱子从底到顶的玉盘（只读）。</summary>
        public IReadOnlyList<int> Peg(int index) => _pegs[index];

        public int Count(int index) => _pegs[index].Count;

        public int TopDisk(int index) => _pegs[index].Count == 0 ? 0 : _pegs[index][_pegs[index].Count - 1];

        public int PegOf(int disk)
        {
            for (int i = 0; i < _pegs.Length; i++)
            {
                if (_pegs[i].Contains(disk)) return i;
            }
            return -1;
        }

        public bool CanMove(int from, int to)
        {
            if (from == to) return false;
            if (from < 0 || from >= _pegs.Length || to < 0 || to >= _pegs.Length) return false;
            if (_pegs[from].Count == 0) return false;
            int disk = TopDisk(from);
            int target = TopDisk(to);
            return target == 0 || disk < target;
        }

        public bool TryMove(int from, int to)
        {
            if (!CanMove(from, to)) return false;
            int disk = TopDisk(from);
            _pegs[from].RemoveAt(_pegs[from].Count - 1);
            _pegs[to].Add(disk);
            return true;
        }

        public bool IsSolved => _pegs[GameConfig.PegCount - 1].Count == DiskCount;

        public int MinMoves => GameConfig.MinMoves(DiskCount);

        /// <summary>
        /// 当前局面到目标柱（最右柱）的最优解，用于提示。
        /// 注意：递归过程中必须同步“模拟”盘的位置，否则子问题会重复读取初始局面。
        /// </summary>
        public List<Move> SolveFromCurrent()
        {
            var moves = new List<Move>();
            var simulated = new int[DiskCount + 1];
            for (int d = 1; d <= DiskCount; d++) simulated[d] = PegOf(d);
            SolveRec(DiskCount, GameConfig.PegCount - 1, simulated, moves);
            return moves;
        }

        private void SolveRec(int disk, int target, int[] pos, List<Move> moves)
        {
            if (disk <= 0) return;
            int from = pos[disk];
            if (from == target)
            {
                SolveRec(disk - 1, target, pos, moves);
                return;
            }
            int other = 3 - from - target;   // 0+1+2 = 3
            SolveRec(disk - 1, other, pos, moves);
            moves.Add(new Move(from, target));
            pos[disk] = target;
            SolveRec(disk - 1, target, pos, moves);
        }

        /// <summary>用于界面显示的错误提示。</summary>
        public string WhyCannotMove(int from, int to)
        {
            if (from == to) return "目标柱与来源柱相同";
            if (_pegs[from].Count == 0) return "这根金柱上没有玉盘";
            if (TopDisk(from) > TopDisk(to) && TopDisk(to) != 0) return "大盘不可置于小盘之上";
            return "无法移动";
        }
    }
}
