// 大气边缘光：给星球套一层淡蓝色光晕。
Shader "StarSea/Atmosphere"
{
    Properties
    {
        _Color ("Glow Color", Color) = (0.35,0.6,1,1)
        _Power ("Rim Power", Float) = 2.5
        _Strength ("Strength", Float) = 1.0
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" }
        Cull Back
        ZWrite Off
        Blend SrcAlpha One

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            struct appdata
            {
                float4 vertex : POSITION;
                float3 normal : NORMAL;
            };

            struct v2f
            {
                float4 pos : SV_POSITION;
                float3 worldNormal : TEXCOORD0;
                float3 viewDir : TEXCOORD1;
            };

            fixed4 _Color;
            float _Power;
            float _Strength;

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.worldNormal = UnityObjectToWorldNormal(v.normal);
                o.viewDir = normalize(WorldSpaceViewDir(v.vertex));
                return o;
            }

            fixed4 frag (v2f i) : SV_Target
            {
                float rim = pow(1.0 - saturate(dot(normalize(i.worldNormal), normalize(i.viewDir))), _Power);
                float a = rim * _Strength;
                return fixed4(_Color.rgb * a, a);
            }
            ENDCG
        }
    }
    Fallback Off
}
