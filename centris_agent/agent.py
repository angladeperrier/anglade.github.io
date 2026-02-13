from __future__ import annotations

import csv
import json
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin
from urllib.request import Request, urlopen

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
}


@dataclass
class ListingAnalysis:
    source_url: str
    listing_url: str
    title: str
    city: str | None
    asking_price: float | None
    area_sqft: float | None
    gross_income_estimate: float | None
    noi_estimate: float | None
    cap_rate_estimate: float | None
    annual_debt_service: float | None
    cash_on_cash_estimate: float | None
    recommendation: str
    analyzed_at: str


class CommercialProfitabilityAgent:
    def __init__(self, config_path: str | Path):
        self.config_path = Path(config_path)
        self.config = self._load_config(self.config_path)

    @staticmethod
    def _load_config(path: Path) -> dict:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    @staticmethod
    def _get_html(url: str) -> str:
        req = Request(url, headers=_HEADERS)
        with urlopen(req, timeout=30) as response:
            return response.read().decode("utf-8", errors="ignore")

    def run_once(self) -> list[ListingAnalysis]:
        all_results: list[ListingAnalysis] = []
        for search_url in self.config["centris"]["search_urls"]:
            listing_urls = self._extract_listing_urls(search_url)
            for listing_url in listing_urls:
                data = self._fetch_listing_data(search_url, listing_url)
                if data:
                    all_results.append(data)
        self._persist_results(all_results)
        return all_results

    def run_forever(self) -> None:
        minutes = int(self.config["agent"]["polling_interval_minutes"])
        while True:
            self.run_once()
            time.sleep(minutes * 60)

    def _extract_listing_urls(self, search_url: str) -> list[str]:
        html = self._get_html(search_url)

        found: set[str] = set()
        for match in re.findall(r'href="([^"]+)"', html):
            if "/fr/" in match and any(word in match.lower() for word in ("commercial", "commerce", "batiment")):
                found.add(urljoin("https://www.centris.ca", match))

        for match in re.findall(r'https://www\.centris\.ca[^"\']+', html):
            if any(word in match.lower() for word in ("commercial", "commerce", "batiment")):
                found.add(match)

        return sorted(found)[: self.config["agent"].get("max_listings_per_run", 20)]

    def _fetch_listing_data(self, source_url: str, listing_url: str) -> ListingAnalysis | None:
        html = self._get_html(listing_url)

        title = self._extract_tag_text(html, "h1") or "Sans titre"
        city = self._extract_city(html)
        asking_price = self._extract_money(html, ["Prix demandé", "Price", "$"])
        area_sqft = self._extract_float_near_keywords(
            html,
            ["Superficie", "Square feet", "pi²", "sqft", "pi ca"],
        )

        if asking_price is None:
            return None

        metrics = self._analyze_profitability(asking_price=asking_price, area_sqft=area_sqft)
        recommendation = "À surveiller"
        if metrics["cap_rate_estimate"] and metrics["cap_rate_estimate"] >= self.config["thresholds"]["min_cap_rate"]:
            recommendation = "Potentiel élevé"
        if metrics["cash_on_cash_estimate"] and metrics["cash_on_cash_estimate"] < self.config["thresholds"]["min_cash_on_cash"]:
            recommendation = "Faible rendement"

        return ListingAnalysis(
            source_url=source_url,
            listing_url=listing_url,
            title=title,
            city=city,
            asking_price=asking_price,
            area_sqft=area_sqft,
            gross_income_estimate=metrics["gross_income_estimate"],
            noi_estimate=metrics["noi_estimate"],
            cap_rate_estimate=metrics["cap_rate_estimate"],
            annual_debt_service=metrics["annual_debt_service"],
            cash_on_cash_estimate=metrics["cash_on_cash_estimate"],
            recommendation=recommendation,
            analyzed_at=datetime.now(timezone.utc).isoformat(),
        )

    @staticmethod
    def _extract_tag_text(html: str, tag: str) -> str | None:
        match = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", html, re.IGNORECASE | re.DOTALL)
        if not match:
            return None
        text = re.sub(r"<[^>]+>", "", match.group(1))
        return " ".join(text.split())

    @staticmethod
    def _extract_city(html: str) -> str | None:
        match = re.search(r'"addressLocality"\s*:\s*"([^"]+)"', html)
        return match.group(1) if match else None

    @staticmethod
    def _extract_money(text: str, _keywords: Iterable[str]) -> float | None:
        pattern = re.compile(r"\$\s?([\d\s,.]+)")
        numbers = [n for n in pattern.findall(text) if len(re.sub(r"\D", "", n)) >= 5]
        if not numbers:
            return None
        return float(re.sub(r"[^\d.]", "", numbers[0].replace(",", "")))

    @staticmethod
    def _extract_float_near_keywords(text: str, keywords: Iterable[str]) -> float | None:
        for kw in keywords:
            pattern = re.compile(rf"{re.escape(kw)}[^\d]{{0,20}}([\d\s,.]{{2,20}})", re.IGNORECASE)
            match = pattern.search(text)
            if match:
                raw = match.group(1).replace(" ", "").replace(",", "")
                clean = re.sub(r"[^\d.]", "", raw)
                if clean:
                    return float(clean)
        return None

    def _analyze_profitability(self, asking_price: float, area_sqft: float | None) -> dict[str, float | None]:
        assumptions = self.config["assumptions"]
        area = area_sqft or assumptions["default_area_sqft"]
        gross_income = area * assumptions["annual_rent_per_sqft"]
        noi = gross_income * (1 - assumptions["vacancy_rate"] - assumptions["operating_expense_ratio"])
        cap_rate = noi / asking_price if asking_price else None

        down_payment = asking_price * assumptions["down_payment_ratio"]
        loan_amount = asking_price - down_payment
        rate = assumptions["interest_rate"]
        years = assumptions["amortization_years"]
        annual_debt_service = self._annual_mortgage_payment(loan_amount, rate, years)
        cash_flow = noi - annual_debt_service
        cash_on_cash = cash_flow / down_payment if down_payment else None

        return {
            "gross_income_estimate": round(gross_income, 2),
            "noi_estimate": round(noi, 2),
            "cap_rate_estimate": round(cap_rate, 4) if cap_rate is not None else None,
            "annual_debt_service": round(annual_debt_service, 2),
            "cash_on_cash_estimate": round(cash_on_cash, 4) if cash_on_cash is not None else None,
        }

    @staticmethod
    def _annual_mortgage_payment(principal: float, annual_rate: float, years: int) -> float:
        monthly_rate = annual_rate / 12
        periods = years * 12
        if monthly_rate == 0:
            return principal / years
        payment = principal * (monthly_rate * (1 + monthly_rate) ** periods) / ((1 + monthly_rate) ** periods - 1)
        return payment * 12

    def _persist_results(self, results: list[ListingAnalysis]) -> None:
        out_dir = Path(self.config["agent"].get("output_dir", "outputs"))
        out_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        json_path = out_dir / f"centris_analysis_{timestamp}.json"
        csv_path = out_dir / f"centris_analysis_{timestamp}.csv"

        payload = [asdict(row) for row in results]
        json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        if results:
            with csv_path.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=list(payload[0].keys()))
                writer.writeheader()
                writer.writerows(payload)
