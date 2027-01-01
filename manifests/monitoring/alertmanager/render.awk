# Les adresses de messagerie ne figurent ni dans Git ni dans les arguments.
# Lire depuis les deux fichiers projetés. Le mot de passe reste dans son fichier.
BEGIN {
  if ((getline sender < "smtp-from") != 1 || (getline recipient < "smtp-to") != 1) exit 1
  if (sender !~ /^[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+$/ ||
      recipient !~ /^[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+$/) exit 1
}
{
  from_count += gsub(/__SMTP_FROM__/, sender)
  to_count += gsub(/__SMTP_TO__/, recipient)
  print
}
END {
  if (from_count != 2 || to_count != 1) exit 1
}
