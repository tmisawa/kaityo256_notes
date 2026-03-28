-- fiximage.lua
-- 単一画像figureの拡張子・パス変換のみを担当する
-- 複数画像figureは preprocess_tex.py で処理済み

function Image(el)
  local src = el.src
  -- .eps / .pdf を .png に変換
  src = src:gsub("%.eps$", ".png")
  src = src:gsub("%.pdf$", ".png")
  -- images/ プレフィックスを付与（既についていなければ）
  if not src:match("^images/") then
    src = "images/" .. src
  end
  el.src = src

  -- bb オプション等の不要な属性を除去
  el.attributes["bb"] = nil

  -- width を style に変換
  local width = el.attributes["width"]
  if width then
    -- 0.45\linewidth -> 45%
    local num = width:match("([%d%.]+)\\linewidth")
    if num then
      local pct = math.floor(tonumber(num) * 100)
      el.attributes["style"] = "width:" .. pct .. "%"
    end
    el.attributes["width"] = nil
  end

  return el
end
