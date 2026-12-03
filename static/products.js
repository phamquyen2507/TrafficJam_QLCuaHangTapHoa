
const byId = (id) => document.getElementById(id);
const isCategory = location.pathname.endsWith("/categories");
const canEdit = document.querySelector(".products-page")?.dataset.canEdit === "1";
const collection = isCategory ? "categories" : "products";
const subject = isCategory ? "danh mục" : "sản phẩm";
const money = new Intl.NumberFormat("vi-VN", {maximumFractionDigits: 0});
const DEFAULT_IMAGE = "/static/img/product-default.png";
const filters = byId("filters");
const productForm = byId("product-form");
let categoryList = [];

async function api(path, options = {}) {
  const response = await fetch("/admin/api/" + path, options);
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    const msg = typeof result.detail === "string" ? result.detail :
      "Dữ liệu không hợp lệ hoặc máy chủ gặp lỗi.";
    throw new Error(msg);
  }
  return result;
}

function textElement(tag, text, className = "") {
  const element = document.createElement(tag);
  if (text !== undefined && text !== null) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function notify(message, error = false) {
  const node = byId("message");
  node.textContent = message;
  node.classList.toggle("error", error);
  node.hidden = !message;
}

function stateText(item) {
  return item.trang_thai === "dang_ban" ? "Đang kinh doanh" : "Ngừng kinh doanh";
}

function action(label, handler, name) {
  const button = textElement("button", label, "product-text-button");
  button.type = "button";
  button.setAttribute("aria-label", label + " " + name);
  button.addEventListener("click", handler);
  return button;
}

function productRow(item) {
  const tr = textElement("tr");
  const actions = textElement("td", undefined, "product-actions");
  if (isCategory) {
    tr.append(
      textElement("td", item.ma_danh_muc),
      textElement("td", item.ten_danh_muc),
      textElement("td", item.mo_ta || "—"),
    );
    if (canEdit) {
      actions.append(
        action("Sửa", () => openCategory(item), item.ten_danh_muc),
        action("Xóa", () => openDelete(item), item.ten_danh_muc),
      );
    } else actions.append(textElement("span", "Chỉ xem"));
  } else {
    const nameCell = textElement("td");
    const info = textElement("div", undefined, "product-cell-name");
    const img = document.createElement("img");
    img.src = DEFAULT_IMAGE;
    img.alt = "";
    info.append(img, textElement("span", item.ten_sp));
    nameCell.append(info);
    tr.append(
      textElement("td", "SP" + String(item.ma_sp).padStart(3, "0")),
      nameCell,
      textElement("td", item.ten_danh_muc || "—"),
      textElement("td", item.don_vi_tinh || "—"),
      textElement("td", money.format(item.gia_ban) + " ₫"),
    );
    const stateCell = textElement("td");
    stateCell.append(textElement("span", stateText(item),
      item.trang_thai === "dang_ban" ? "product-badge active" : "product-badge"));
    tr.append(stateCell);
    actions.append(action("Xem", () => openDetail(item), item.ten_sp));
    if (canEdit) {
      actions.append(
        action("Sửa", () => openProduct(item), item.ten_sp),
        action("Xóa", () => openDelete(item), item.ten_sp),
      );
    }
  }
  tr.append(actions);
  return tr;
}

function fillCategories(select, chosen = "") {
  select.replaceChildren(new Option("Chọn danh mục", ""));
  for (const category of categoryList) {
    select.add(new Option(category.ten_danh_muc, String(category.ma_danh_muc)));
  }
  select.value = chosen === null || chosen === undefined ? "" : String(chosen);
}

async function refresh() {
  try {
    categoryList = await api("categories");
    if (!isCategory) {
      const field = filters.elements.ma_danh_muc;
      const selected = field.value;
      field.replaceChildren(new Option("Tất cả danh mục", ""));
      for (const cat of categoryList) field.add(new Option(cat.ten_danh_muc, cat.ma_danh_muc));
      field.value = selected;
    }
    const q = new URLSearchParams(new FormData(filters));
    for (const key of [...q.keys()]) if (!q.get(key)) q.delete(key);
    const items = isCategory ? categoryList : await api("products?" + q.toString());
    byId("table-body").replaceChildren(...items.map(productRow));
    if (!items.length) {
      const tr = textElement("tr");
      const td = textElement("td", "Không tìm thấy " + subject + ".", "products-empty");
      td.colSpan = isCategory ? 4 : 7;
      tr.append(td);
      byId("table-body").append(tr);
    }
    byId("count").textContent = "Đang hiển thị " + items.length + " " + subject;
    byId("add").disabled = !canEdit;
  } catch (error) {
    notify(error.message, true);
  }
}

function fillForm(form, data) {
  form.reset();
  form.querySelector(".product-form-error").hidden = true;
  for (const [key, value] of Object.entries(data || {})) {
    if (form.elements[key]) form.elements[key].value = value ?? "";
  }
}

function openProduct(item = null) {
  fillForm(productForm, item);
  fillCategories(productForm.elements.ma_danh_muc, item?.ma_danh_muc ?? "");
  productForm.dataset.id = item?.ma_sp ?? "";
  byId("product-dialog-title").textContent = item ? "Sửa sản phẩm" : "Thêm sản phẩm";
  byId("product-dialog").showModal();
}

function openCategory(item = null) {
  const form = byId("category-form");
  fillForm(form, item);
  form.dataset.id = item?.ma_danh_muc ?? "";
  byId("category-dialog-title").textContent = item ? "Sửa danh mục" : "Thêm danh mục";
  byId("category-dialog").showModal();
}

async function openDetail(item) {
  try {
    const product = await api("products/" + item.ma_sp);
    const details = [
      ["Mã sản phẩm", product.ma_sp], ["Tên sản phẩm", product.ten_sp],
      ["Danh mục", item.ten_danh_muc], ["Mã vạch", product.ma_vach],
      ["Đơn vị tính", product.don_vi_tinh],
      ["Giá bán", money.format(product.gia_ban) + " ₫"],
      ["Trạng thái", stateText(product)],
    ];
    const dl = document.createElement("dl");
    for (const [name, value] of details) {
      dl.append(textElement("dt", name), textElement("dd", value || "—"));
    }
    byId("detail-content").replaceChildren(dl);
    byId("detail-dialog").showModal();
  } catch (error) { notify(error.message, true); }
}

function openDelete(item) {
  const form = byId("delete-form");
  fillForm(form);
  form.dataset.id = isCategory ? item.ma_danh_muc : item.ma_sp;
  byId("delete-title").textContent = "Xóa " + subject;
  byId("delete-description").textContent =
    "Xác nhận xóa “" + (isCategory ? item.ten_danh_muc : item.ten_sp) +
    "”?" + (isCategory ? "" : " Nếu đã có giao dịch hoặc còn tồn, sản phẩm chỉ được ngừng kinh doanh.");
  byId("delete-dialog").showModal();
}

async function submit(event, remove = false) {
  event.preventDefault();
  const form = event.currentTarget;
  const id = form.dataset.id;
  const button = form.querySelector('[type="submit"]');
  const errorBox = form.querySelector(".product-form-error");
  button.disabled = true;
  errorBox.hidden = true;
  try {
    const options = { method: remove ? "DELETE" : id ? "PUT" : "POST" };
    if (!remove) {
      options.headers = {"Content-Type": "application/json"};
      options.body = JSON.stringify(Object.fromEntries(new FormData(form)));
    }
    const result = await api(collection + (id ? "/" + id : ""), options);
    form.closest("dialog").close();
    await refresh();
    notify(remove ? (result.deleted ? "Đã xóa " + subject + "." :
      "Sản phẩm đã chuyển sang Ngừng kinh doanh.") : "Đã lưu " + subject + ".");
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  } finally { button.disabled = false; }
}

byId("page-title").textContent = isCategory ? "Danh mục" : "Quản lý sản phẩm";
byId("nav-" + collection).setAttribute("aria-current", "page");
filters.hidden = isCategory;
byId("add").hidden = !canEdit;
byId("add").disabled = !canEdit;
byId("add").textContent = "+ Thêm " + subject;
byId("add").addEventListener("click", () => isCategory ? openCategory() : openProduct());
const columns = isCategory
  ? ["Mã", "Tên danh mục", "Mô tả", "Thao tác"]
  : ["Mã", "Sản phẩm", "Danh mục", "Đơn vị", "Giá bán", "Trạng thái", "Thao tác"];
const tr = textElement("tr");
for (const name of columns) tr.append(textElement("th", name));
byId("table-head").append(tr);
filters.addEventListener("submit", (event) => { event.preventDefault(); notify(""); refresh(); });
filters.addEventListener("change", (event) => { if (event.target.tagName === "SELECT") refresh(); });
filters.addEventListener("reset", () => { notify(""); setTimeout(refresh, 0); });
byId("product-form").addEventListener("submit", submit);
byId("category-form").addEventListener("submit", submit);
byId("delete-form").addEventListener("submit", (event) => submit(event, true));
document.querySelectorAll("[data-close]").forEach(button => {
  button.addEventListener("click", () => button.closest("dialog").close());
});
refresh();
