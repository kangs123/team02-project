"""단위는 원, 분, 일. 시간 환산액은 현금 지출과 분리한다."""
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class Plan:
    days: int = 4
    weeks: int = 15
    months: int = 4
    home: int = 90
    room: int = 10
    fare: int = 1800
    near: int = 0
    rent: int = 350000
    fees: int = 60000
    extra: int = 50000
    setup: int = 0
    value: int = 10320

    def result(self):
        rides = 2 * self.days * self.weeks
        home_cost = rides * self.fare
        room_cost = rides * self.near + (self.rent+self.fees+self.extra)*self.months + self.setup
        minutes = rides * (self.home-self.room)
        delta = room_cost-home_cost
        # 60배 정수로 비교해 동점에서 부동소수점 오차를 방지한다.
        gain60 = minutes*self.value - delta*60
        return dict(home_cost=home_cost, room_cost=room_cost, delta=delta,
                    minutes=minutes, gain=gain60/60,
                    limit=self.rent+gain60/(60*self.months),
                    winner='자취' if gain60>0 else '통학' if gain60<0 else '동점')

    def scenario(self, **changes):
        return replace(self, **changes).result()

EXAMPLES = {
    '주 4일 · 기본': Plan(),
    '주 3일 · 공강': Plan(days=3),
    '주 5일 · 매일 등교': Plan(days=5),
    '편도 30분 · 근거리': Plan(home=30, fare=1600),
}
