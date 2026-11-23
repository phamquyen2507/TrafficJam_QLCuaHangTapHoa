const select = (id) => document.getElementById(id);
const isCategory = location.pathname.endsWith("/categories");
const collection = isCategory ? "categories" : "products";
const subject = isCategory ? "danh mục" : "sản phẩm";
const defaultImage = "/product-assets/product-default.png";
const money = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
const filters = select("filters");
const productForm = select("product-form");
let categoryList = [];
let lastRequest = 0;
let previewUrl;

async function api(path, options) {
  const response = await fetch("/admin/api/" + path, options);
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    const message = typeof detail === "string" ? detail : "Dữ liệu chưa hợp lệ hoặc máy chủ gặp lỗi.";
    throw new Error(message);
  }
  return response.json();
}

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  return node;
}

function notify(text, error = false) {
  const node = select("message");
  node.textContent = text;
  node.classList.toggle("error", error);
  node.hidden = !text;
}

function thumbnail(path, className = "") {
  const img = element("img", undefined, "thumb " + className);
  // Chỉ hiển thị ảnh cục bộ của ứng dụng.
  img.src = path?.startsWith("/product-images/") || path?.startsWith("blob:") ? path : defaultImage;
  img.alt = "";
  img.addEventListener("error", () => { img.src = defaultImage; }, { once: true });
  return img;
}

function statusText(item, category = isCategory) {
  if (category) return item.trang_thai === 1 ? "Đang hoạt động" : "Ngừng hoạt động";
  return item.trang_thai === 1 ? "Đang kinh doanh" : "Ngừng kinh doanh";
}

function action(label, callback, name) {
  const button = element("button", label, "plain");
  button.type = "button";
  button.setAttribute("aria-label", label + " " + name);
  button.addEventListener("click", callback);
  return button;
}

function rowFor(item) {
  const row = element("tr");
  const status = element("span", statusText(item), item.trang_thai === 1 ? "badge active" : "badge");
  const actions = element("td", undefined, "actions");
  if (isCategory) {
    row.append(element("td", item.ma_danh_muc, "numeric"), element("td", item.ten_danh_muc),
      element("td", item.mo_ta || "—"));
    actions.append(action("Sửa", () => openCategory(item), item.ten_danh_muc));
  } else {
    const cell = element("td");
    const title = element("div", undefined, "item");
    title.append(thumbnail(item.hinh_anh), element("span", item.ten_sp));
    cell.append(title);
    row.append(element("td", item.ma_sp, "numeric"), cell, element("td", item.ten_danh_muc || "—"),
      element("td", item.don_vi_tinh), element("td", money.format(item.gia_ban) + " ₫", "numeric"));
    actions.append(action("Xem", () => openDetail(item), item.ten_sp),
      action("Sửa", () => openProduct(item), item.ten_sp));
  }
  actions.append(action("Xóa", () => openDelete(item), isCategory ? item.ten_danh_muc : item.ten_sp));
  const cell = element("td");
  cell.append(status);
  row.append(cell, actions);
  return row;
}

function emptyTable(message) {
  const row = element("tr");
  const cell = element("td", message, "empty");
  cell.colSpan = isCategory ? 5 : 7;
  row.append(cell);
  select("table-body").replaceChildren(row);
}

function fillCategories(control, currentValue = "", activeOnly = false) {
  const options = categoryList.filter((item) =>
    !activeOnly || item.trang_thai === 1 || item.ma_danh_muc === currentValue
  );
  control.replaceChildren(new Option(activeOnly ? "Chọn danh mục" : "Tất cả danh mục", ""));
  for (const item of options) {
    const name = item.ten_danh_muc + (item.trang_thai === 0 && activeOnly ? " (đã ngừng)" : "");
    control.add(new Option(name, item.ma_danh_muc));
  }
  control.value = currentValue;
}

async function refresh(reloadCategories = false) {
  const request = ++lastRequest;
  try {
    if (reloadCategories || isCategory) {
      const items = await api("categories");
      if (request !== lastRequest) return;
      categoryList = items;
      select("add").disabled = false;
      if (!isCategory) {
        const dropdown = filters.elements.ma_danh_muc;
        fillCategories(dropdown, dropdown.value);
      }
    }
    const query = new URLSearchParams(new FormData(filters));
    for (const key of [...query.keys()]) {
      if (!query.get(key)) query.delete(key);
    }
    const items = isCategory ? categoryList : await api("products?" + query);
    if (request !== lastRequest) return;
    if (items.length) select("table-body").replaceChildren(...items.map(rowFor));
    else emptyTable("Không tìm thấy " + subject + ".");
    select("count").textContent = items.length + " " + subject;
  } catch (error) {
    if (request !== lastRequest) return;
    select("count").textContent = "";
    emptyTable("Chưa tải được dữ liệu.");
    notify(error.message, true);
  }
}

function fillForm(form, item) {
  form.reset();
  form.querySelector(".form-error").hidden = true;
  for (const [key, value] of Object.entries(item || {})) {
    if (form.elements[key]) form.elements[key].value = value ?? "";
  }
}

function releasePreviewUrl() {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = undefined;
}

function setPreview(path) {
  select("image-preview").replaceChildren(thumbnail(path));
}

function openProduct(item) {
  fillForm(productForm, item);
  fillCategories(productForm.elements.ma_danh_muc, item?.ma_danh_muc ?? "", true);
  productForm.dataset.id = item?.ma_sp ?? "";
  productForm.dataset.image = item?.hinh_anh ?? "";
  select("product-dialog-title").textContent = item ? "Sửa sản phẩm #" + item.ma_sp : "Thêm sản phẩm";
  select("remove-image").hidden = !item?.hinh_anh;
  setPreview(item?.hinh_anh);
  select("product-dialog").showModal();
}

function openCategory(item) {
  const form = select("category-form");
  fillForm(form, item);
  form.dataset.id = item?.ma_danh_muc ?? "";
  select("category-dialog-title").textContent = item ? "Sửa danh mục" : "Thêm danh mục";
  select("category-dialog").showModal();
}

async function openDetail(item) {
  try {
    const product = await api("products/" + item.ma_sp);
    const entries = [
      ["Mã sản phẩm", product.ma_sp], ["Tên", product.ten_sp],
      ["Danh mục", item.ten_danh_muc], ["Mã vạch", product.ma_vach],
      ["Đơn vị tính", product.don_vi_tinh], ["Giá bán", money.format(product.gia_ban) + " ₫"],
      ["Trạng thái", statusText(product, false)], ["Mô tả", product.mo_ta],
    ];
    const list = element("dl");
    for (const [label, value] of entries) {
      list.append(element("dt", label), element("dd", value || "—"));
    }
    select("detail-content").replaceChildren(thumbnail(product.hinh_anh, "detail-photo"), list);
    select("detail-dialog").showModal();
  } catch (error) {
    notify(error.message, true);
  }
}

function openDelete(item) {
  const form = select("delete-form");
  fillForm(form);
  form.dataset.id = isCategory ? item.ma_danh_muc : item.ma_sp;
  const name = isCategory ? item.ten_danh_muc : item.ten_sp;
  select("delete-title").textContent = "Xóa " + subject;
  select("delete-description").textContent = "Bạn muốn xóa “" + name + "”?"
    + (isCategory ? "" : " Sản phẩm có giao dịch hoặc còn tồn sẽ chuyển sang Ngừng kinh doanh.");
  select("delete-dialog").showModal();
}

async function submit(event, remove = false) {
  event.preventDefault();
  const form = event.currentTarget;
  const id = form.dataset.id;
  const submitButton = form.querySelector('[type="submit"]');
  const errorMessage = form.querySelector(".form-error");
  errorMessage.hidden = true;
  submitButton.disabled = true;
  try {
    let body;
    let headers;
    if (!remove) {
      const data = new FormData(form);
      if (isCategory) {
        body = JSON.stringify(Object.fromEntries(data));
        headers = { "Content-Type": "application/json" };
      } else {
        if (!data.get("anh")?.size) data.delete("anh");
        body = data;
      }
    }
    const result = await api(collection + (id ? "/" + id : ""), {
      method: remove ? "DELETE" : id ? "PUT" : "POST",
      body,
      headers,
    });
    form.closest("dialog").close();
    notify("");
    await refresh(isCategory);
    const message = remove
      ? (result.deleted ? "Đã xóa " + subject + "." : "Đã chuyển sản phẩm sang Ngừng kinh doanh.")
      : "Đã lưu " + subject + ".";
    if (select("message").hidden) notify(message);
  } catch (error) {
    errorMessage.textContent = error.message;
    errorMessage.hidden = false;
  } finally {
    submitButton.disabled = false;
  }
}

const pageTitle = isCategory ? "Danh mục" : "Sản phẩm";
select("page-title").textContent = pageTitle;
document.title = pageTitle + " | Tạp Hóa TSA";
select("nav-" + collection).setAttribute("aria-current", "page");
filters.hidden = isCategory;
select("add").disabled = true;
select("add").textContent = "+ Thêm " + subject;
select("add").addEventListener("click", () => isCategory ? openCategory() : openProduct());
const columns = isCategory
  ? ["Mã", "Tên danh mục", "Mô tả", "Trạng thái", "Thao tác"]
  : ["Mã", "Sản phẩm", "Danh mục", "Đơn vị", "Giá bán", "Trạng thái", "Thao tác"];
const headingRow = element("tr");
for (const title of columns) {
  const th = element("th", title);
  th.scope = "col";
  headingRow.append(th);
}
select("table-head").append(headingRow);

filters.addEventListener("submit", (event) => {
  event.preventDefault();
  notify("");
  refresh();
});
filters.addEventListener("change", (event) => {
  if (event.target.tagName === "SELECT") {
    notify("");
    refresh();
  }
});
filters.addEventListener("reset", () => {
  notify("");
  setTimeout(() => refresh(), 0);
});
for (const id of ["product-form", "category-form"]) select(id).addEventListener("submit", submit);
select("delete-form").addEventListener("submit", (event) => submit(event, true));
document.querySelectorAll("[data-close]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});
productForm.elements.anh.addEventListener("change", () => {
  releasePreviewUrl();
  const file = productForm.elements.anh.files[0];
  if (file) {
    productForm.elements.xoa_anh.checked = false;
    previewUrl = URL.createObjectURL(file);
  }
  setPreview(previewUrl || productForm.dataset.image);
});
productForm.elements.xoa_anh.addEventListener("change", (event) => {
  if (event.target.checked) {
    productForm.elements.anh.value = "";
    releasePreviewUrl();
  }
  setPreview(event.target.checked ? defaultImage : productForm.dataset.image);
});
select("product-dialog").addEventListener("close", releasePreviewUrl);
emptyTable("Đang tải…");
refresh(true);
