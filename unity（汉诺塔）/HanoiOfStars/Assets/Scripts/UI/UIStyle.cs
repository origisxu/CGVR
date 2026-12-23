using System;
using UnityEngine;
using UnityEngine.UI;

namespace StarHanoi
{
    /// <summary>
    /// uGUI 控件工厂：圆角面板、按钮、中文文本等。
    /// 所有界面都由代码构建，便于工程复用与版本管理。
    /// </summary>
    public static class UIStyle
    {
        private static Sprite _rounded;
        private static Sprite _vignette;

        public static Sprite Rounded
        {
            get
            {
                if (_rounded == null) _rounded = CreateRoundedSprite(64, 16);
                return _rounded;
            }
        }

        public static Sprite Vignette
        {
            get
            {
                if (_vignette == null)
                {
                    var tex = MeshLibrary.Tex("vignette");
                    if (tex != null)
                    {
                        _vignette = Sprite.Create(tex, new Rect(0, 0, tex.width, tex.height),
                            new Vector2(0.5f, 0.5f), 100f);
                    }
                }
                return _vignette;
            }
        }

        public static Sprite TexSprite(string textureName)
        {
            var tex = MeshLibrary.Tex(textureName);
            if (tex == null) return null;
            return Sprite.Create(tex, new Rect(0, 0, tex.width, tex.height), new Vector2(0.5f, 0.5f), 100f);
        }

        public static RectTransform Rect(Transform parent, string name, Vector2 anchor,
                                         Vector2 pivot, Vector2 position, Vector2 size)
        {
            var go = new GameObject(name, typeof(RectTransform));
            var rt = (RectTransform)go.transform;
            rt.SetParent(parent, false);
            rt.anchorMin = anchor;
            rt.anchorMax = anchor;
            rt.pivot = pivot;
            rt.anchoredPosition = position;
            rt.sizeDelta = size;
            return rt;
        }

        /// <summary>建立一个可拉伸到父级的全屏 Rect。</summary>
        public static RectTransform Stretch(Transform parent, string name)
        {
            var go = new GameObject(name, typeof(RectTransform));
            var rt = (RectTransform)go.transform;
            rt.SetParent(parent, false);
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;
            return rt;
        }

        public static Image Panel(Transform parent, string name, Vector2 anchor, Vector2 pivot,
                                  Vector2 position, Vector2 size, Color color, bool outline = true,
                                  float outlineAlpha = 0.55f)
        {
            var rt = Rect(parent, name, anchor, pivot, position, size);
            var img = rt.gameObject.AddComponent<Image>();
            img.sprite = Rounded;
            img.type = Image.Type.Sliced;
            img.color = color;
            img.raycastTarget = false;
            if (outline)
            {
                var ol = rt.gameObject.AddComponent<Outline>();
                ol.effectColor = new Color(GameConfig.Gold.r, GameConfig.Gold.g, GameConfig.Gold.b, outlineAlpha);
                ol.effectDistance = new Vector2(1.6f, -1.6f);
            }
            return img;
        }

        public static Text Label(Transform parent, string name, string content, int size, Color color,
                                 TextAnchor align, Vector2 anchor, Vector2 pivot, Vector2 position, Vector2 rectSize,
                                 bool bold = false, float lineSpacing = 1.1f)
        {
            var rt = Rect(parent, name, anchor, pivot, position, rectSize);
            var text = rt.gameObject.AddComponent<Text>();
            text.font = MeshLibrary.UIFont;
            text.text = content;
            text.fontSize = size;
            text.color = color;
            text.alignment = align;
            text.lineSpacing = lineSpacing;
            text.supportRichText = true;
            text.horizontalOverflow = HorizontalWrapMode.Wrap;
            text.verticalOverflow = VerticalWrapMode.Overflow;
            text.raycastTarget = false;
            if (bold) text.fontStyle = FontStyle.Bold;

            var outline = rt.gameObject.AddComponent<Outline>();
            outline.effectColor = new Color(0f, 0f, 0f, 0.65f);
            outline.effectDistance = new Vector2(1.2f, -1.2f);
            return text;
        }

        public static Button Button(Transform parent, string name, string label, Vector2 anchor, Vector2 pivot,
                                    Vector2 position, Vector2 size, Action onClick, bool primary = true)
        {
            var rt = Rect(parent, name, anchor, pivot, position, size);
            var img = rt.gameObject.AddComponent<Image>();
            img.sprite = Rounded;
            img.type = Image.Type.Sliced;
            img.color = primary ? new Color(0.13f, 0.18f, 0.28f, 0.96f) : new Color(0.08f, 0.11f, 0.18f, 0.85f);

            var ol = rt.gameObject.AddComponent<Outline>();
            ol.effectColor = primary ? GameConfig.Gold : new Color(0.5f, 0.58f, 0.7f, 0.8f);
            ol.effectDistance = new Vector2(1.8f, -1.8f);

            var btn = rt.gameObject.AddComponent<Button>();
            btn.targetGraphic = img;
            var colors = btn.colors;
            colors.normalColor = Color.white;
            colors.highlightedColor = new Color(1.12f, 1.12f, 1.12f, 1f);
            colors.pressedColor = new Color(0.86f, 0.86f, 0.86f, 1f);
            colors.selectedColor = Color.white;
            btn.colors = colors;
            btn.onClick.AddListener(() =>
            {
                onClick?.Invoke();
            });

            var text = Label(rt, "Label", label, 26, primary ? GameConfig.Gold : GameConfig.Paper,
                TextAnchor.MiddleCenter, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, size);
            text.raycastTarget = false;
            return btn;
        }

        public static CanvasGroup Group(Transform parent, string name)
        {
            var rt = Stretch(parent, name);
            var group = rt.gameObject.AddComponent<CanvasGroup>();
            group.alpha = 0f;
            group.interactable = false;
            group.blocksRaycasts = false;
            return group;
        }

        public static void SetGroup(CanvasGroup group, bool visible)
        {
            if (group == null) return;
            group.alpha = visible ? 1f : 0f;
            group.interactable = visible;
            group.blocksRaycasts = visible;
            group.gameObject.SetActive(true);
        }

        private static Sprite CreateRoundedSprite(int size, int radius)
        {
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false)
            {
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear,
                name = "RoundedRect",
            };
            var pixels = new Color32[size * size];
            float half = size * 0.5f;
            float inner = half - radius;
            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    float px = Mathf.Abs(x + 0.5f - half) - inner;
                    float py = Mathf.Abs(y + 0.5f - half) - inner;
                    float qx = Mathf.Max(px, 0f);
                    float qy = Mathf.Max(py, 0f);
                    float dist = Mathf.Sqrt(qx * qx + qy * qy) + Mathf.Min(Mathf.Max(px, py), 0f) - radius;
                    float alpha = Mathf.Clamp01(0.5f - dist);
                    pixels[y * size + x] = new Color32(255, 255, 255, (byte)(alpha * 255));
                }
            }
            tex.SetPixels32(pixels);
            tex.Apply();
            return Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f), 100f, 0,
                SpriteMeshType.FullRect, new Vector4(radius, radius, radius, radius));
        }
    }
}
