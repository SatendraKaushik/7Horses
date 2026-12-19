(module
  ;; Suggest tracking for shipped orders, otherwise show the status alone.
  ;; No host functions, strings, credentials or order identifiers.
  (func (export "suggest") (param $status i32) (result i32)
    local.get $status
    i32.const 2
    i32.eq))
