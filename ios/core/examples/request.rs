use std::io::Read;

fn main() -> std::io::Result<()> {
    let mut request = String::new();
    std::io::stdin().read_to_string(&mut request)?;
    print!("{}", timeline_core::execute(&request));
    Ok(())
}
