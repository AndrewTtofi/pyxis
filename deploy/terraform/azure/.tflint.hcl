# tflint --recursive (from this folder). The Terraform ruleset with every rule on.
plugin "terraform" {
  enabled = true
  preset  = "all"
}
