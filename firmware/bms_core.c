#include "bms_core.h"
#include <math.h>
struct bms_config bms_default_config(void) {
 struct bms_config c={4.2,4.1,2.8,3.0,10,8,20,16,55,50,1.0,.3,.2,.5}; return c;
}
int bms_config_valid(const struct bms_config *c) {
 double values[]={c->ov_trip,c->ov_release,c->uv_trip,c->uv_release,c->charge_oc_trip,c->charge_oc_release,c->discharge_oc_trip,c->discharge_oc_release,c->ot_trip,c->ot_release,c->communication_timeout,c->communication_release_age,c->trip_delay,c->recovery_delay};
 for(unsigned i=0;i<sizeof values/sizeof values[0];i++) if(!isfinite(values[i])) return 0;
 return c->ov_trip>c->ov_release && c->ov_release>c->uv_release && c->uv_release>c->uv_trip && c->uv_trip>0 && c->charge_oc_trip>c->charge_oc_release && c->charge_oc_release>=0 && c->discharge_oc_trip>c->discharge_oc_release && c->discharge_oc_release>=0 && c->ot_trip>c->ot_release && c->communication_timeout>c->communication_release_age && c->communication_release_age>=0 && c->trip_delay>=0 && c->recovery_delay>=0;
}
void bms_init(struct bms_state *s) {
 s->previous_time=-1; s->last_heartbeat=-1;
 for(int i=0;i<BMS_CHANNELS;i++) {s->channel[i].active=0;s->channel[i].trip_since=-1;s->channel[i].recovery_since=-1;}
}
static void update(struct bms_channel *ch,int trip,int release,double t,double td,double rd) {
 if(ch->active) {
  ch->trip_since=-1;
  if(release) {if(ch->recovery_since<0) ch->recovery_since=t; if(t-ch->recovery_since>=rd-1e-9) {ch->active=0;ch->recovery_since=-1;}}
  else ch->recovery_since=-1;
 } else {
  ch->recovery_since=-1;
  if(trip) {if(ch->trip_since<0) ch->trip_since=t; if(t-ch->trip_since>=td-1e-9) {ch->active=1;ch->trip_since=-1;}}
  else ch->trip_since=-1;
 }
}
int bms_step(struct bms_state *s,const struct bms_config *c,const struct bms_sample *x,struct bms_result *r) {
 double t=x->time_s;
 if(!bms_config_valid(c)||!isfinite(t)||t<0||t<=s->previous_time) return -1;
 s->previous_time=t;
 if(s->last_heartbeat<0) s->last_heartbeat=t;
 if(x->heartbeat) s->last_heartbeat=t;
 double age=t-s->last_heartbeat;
 int valid=isfinite(x->max_cell_v)&&isfinite(x->min_cell_v)&&isfinite(x->current_a)&&isfinite(x->temp_c)&&x->max_cell_v>=x->min_cell_v&&x->min_cell_v>0;
 int trip[BMS_CHANNELS]={valid&&x->max_cell_v>=c->ov_trip, valid&&x->min_cell_v<=c->uv_trip, valid&&x->current_a>=c->charge_oc_trip, valid&&-x->current_a>=c->discharge_oc_trip, valid&&x->temp_c>=c->ot_trip, age>=c->communication_timeout-1e-9, !valid};
 int release[BMS_CHANNELS]={valid&&x->max_cell_v<=c->ov_release, valid&&x->min_cell_v>=c->uv_release, valid&&x->current_a<=c->charge_oc_release, valid&&-x->current_a<=c->discharge_oc_release, valid&&x->temp_c<=c->ot_release, age<=c->communication_release_age+1e-9, valid};
 unsigned mask=0;
 for(int i=0;i<BMS_CHANNELS;i++) {
  if(!valid && i<5) {s->channel[i].trip_since=-1;s->channel[i].recovery_since=-1;}
  else update(&s->channel[i],trip[i],release[i],t,i>=5?0:c->trip_delay,c->recovery_delay);
  if(s->channel[i].active) mask|=1u<<i;
 }
 r->mask=mask;r->charge_enabled=!(mask&BMS_CHARGE_BLOCK);r->discharge_enabled=!(mask&BMS_DISCHARGE_BLOCK);r->heartbeat_age_s=age;return 0;
}
