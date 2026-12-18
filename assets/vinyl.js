export const wrapShader=`
uniform vec3 wrapInk;
uniform vec4 wrapLayout;
vec3 vinylPaint(vec3 color,vec3 p,float type){
  if(type<.5)return color;
  float x=p.x-wrapLayout.y+p.z*wrapLayout.z,w=wrapLayout.x;
  float d=type<1.5?abs(abs(x)-w*1.9)-w:type<2.5?abs(x)-w:
    type<3.5?.8+wrapLayout.y-p.y:type<4.5?abs(mod(x+w*2.,w*4.)-w*2.)-w:
    abs(p.y-.69-wrapLayout.y+p.z*wrapLayout.z)-w;
  float aa=max(.002,fwidth(d));
  return mix(color,wrapInk*(.32+.72*max(color.r,max(color.g,color.b)))+.13*color,
    wrapLayout.w*(1.-smoothstep(-aa,aa,d)));
}`;
