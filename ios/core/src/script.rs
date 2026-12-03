#[cfg(feature = "quickjs")]
mod engine {
    use std::ffi::{c_char, c_void, CStr};
    use std::ptr;

    #[cfg_attr(target_os = "windows", link(name = "timeline_js"))]
    unsafe extern "C" {
        fn timeline_js_open(source: *const u8, len: usize, error: *mut *mut c_char) -> *mut c_void;
        fn timeline_js_call(
            handle: *mut c_void,
            line: *const u8,
            len: usize,
            metadata: *const u8,
            meta_len: usize,
            error: *mut *mut c_char,
        ) -> *mut c_char;
        fn timeline_js_free(data: *mut c_char);
        fn timeline_js_close(handle: *mut c_void);
    }

    pub struct Script(*mut c_void);

    fn take(data: *mut c_char) -> Option<String> {
        if data.is_null() {
            return None;
        }
        unsafe {
            let text = CStr::from_ptr(data).to_string_lossy().into_owned();
            timeline_js_free(data);
            Some(text)
        }
    }

    impl Script {
        pub fn new(source: &str) -> Result<Self, String> {
            if source.len() > 131072 {
                return Err("脚本最多 128 KiB。".into());
            }
            let source = std::ffi::CString::new(source).map_err(|_| "脚本含有空字符。")?;
            let mut error = ptr::null_mut();
            let handle = unsafe {
                timeline_js_open(source.as_ptr().cast(), source.as_bytes().len(), &mut error)
            };
            if handle.is_null() {
                return Err(take(error).unwrap_or_else(|| "QuickJS-ng 初始化失败。".into()));
            }
            Ok(Self(handle))
        }

        pub fn call(
            &self,
            line: &str,
            date: [u32; 3],
            language: &str,
        ) -> Result<serde_json::Value, String> {
            if line.len() > 262144 {
                return Ok(serde_json::Value::Null);
            }
            let meta = serde_json::json!({"year":date[0],"month":date[1],"day":date[2],"language":language}).to_string();
            let meta = std::ffi::CString::new(meta).map_err(|_| "无效的脚本参数。")?;
            let mut error = ptr::null_mut();
            let value = unsafe {
                timeline_js_call(
                    self.0,
                    line.as_ptr(),
                    line.len(),
                    meta.as_ptr().cast(),
                    meta.as_bytes().len(),
                    &mut error,
                )
            };
            let text = take(value)
                .ok_or_else(|| take(error).unwrap_or_else(|| "脚本执行失败。".into()))?;
            let result: serde_json::Value =
                serde_json::from_str(&text).map_err(|e| e.to_string())?;
            match &result {
                serde_json::Value::Null => {}
                serde_json::Value::String(text)
                    if !text.trim().is_empty() && !text.contains(['\r', '\n']) => {}
                serde_json::Value::Object(fields)
                    if fields.len() == 1
                        && fields.get("category").and_then(|v| v.as_str()).is_some_and(
                            |name| {
                                !name.trim().is_empty()
                                    && name.trim().chars().count() <= 80
                                    && !name.chars().any(char::is_control)
                            },
                        ) => {}
                _ => return Err("脚本需返回 null、单行文本或包含 category 的对象。".into()),
            }
            Ok(result)
        }
    }

    impl Drop for Script {
        fn drop(&mut self) {
            unsafe { timeline_js_close(self.0) }
        }
    }
}

#[cfg(feature = "quickjs")]
pub use engine::Script;

#[cfg(not(feature = "quickjs"))]
pub struct Script;

#[cfg(not(feature = "quickjs"))]
impl Script {
    pub fn new(_: &str) -> Result<Self, String> {
        Err("QuickJS-ng is unavailable in this build.".into())
    }
    pub fn call(&self, _: &str, _: [u32; 3], _: &str) -> Result<serde_json::Value, String> {
        Err("QuickJS-ng is unavailable in this build.".into())
    }
}
