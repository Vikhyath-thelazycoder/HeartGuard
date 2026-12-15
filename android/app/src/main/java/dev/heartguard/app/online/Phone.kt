package dev.heartguard.app.online

/**
 * Phone numbers in the form Supabase keeps them and the contacts table checks: digits only,
 * country code first, no plus (e.g. 919876543210).
 */
object Phone {
    private val VALID = Regex("^[1-9][0-9]{7,14}$")

    /**
     * Normalises what a person types. A plain 10-digit number, or one with a leading 0, is taken
     * as Indian (+91). Returns null when it cannot be a phone number.
     */
    fun normalize(input: String, defaultCountry: String = "91"): String? {
        val text = input.trim()
        var digits = text.filter(Char::isDigit)
        when {
            text.startsWith("+") -> Unit
            digits.startsWith("00") -> digits = digits.drop(2)
            digits.length == 11 && digits.startsWith("0") -> digits = defaultCountry + digits.drop(1)
            digits.length == 10 -> digits = defaultCountry + digits
        }
        return digits.takeIf { VALID.matches(it) }
    }

    /** +91 98765 43210 for Indian numbers, +<digits> otherwise. */
    fun display(digits: String): String =
        if (digits.length == 12 && digits.startsWith("91")) "+91 ${digits.substring(2, 7)} ${digits.substring(7)}"
        else "+$digits"
}
